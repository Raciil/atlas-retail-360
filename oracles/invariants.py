"""Independent invariants for a written dataset (PDF section 04).

Reads the files exactly as a consumer would (CSV / JSONL / Parquet) and checks business
invariants. Imports NOTHING from generator/: if the generator is wrong, this file notices.

Usage:
    python -m oracles.invariants --dir data/raw/standard/clean
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq

from oracles.reference_calc import allocate
from oracles.reference_extra import find_gaps, find_overlaps

COUNTRY_CURRENCY = {"FR": "EUR", "CH": "CHF", "TN": "TND"}
BATCH = "B0001_FULL"


# --------------------------------------------------------------------------
# Reading and parsing
# --------------------------------------------------------------------------
def _read(folder: Path, name: str) -> list[dict]:
    path = next(iter(sorted((folder / name).glob(f"{name}__{BATCH}.*"))))
    if path.suffix == ".csv":
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    if path.suffix == ".jsonl":
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    return pq.read_table(path).to_pylist()


def _dec(x) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _date(x) -> date | None:
    if x in (None, ""):
        return None
    return x if isinstance(x, date) and not isinstance(x, datetime) else date.fromisoformat(str(x)[:10])


def _dt(x) -> datetime | None:
    if x in (None, ""):
        return None
    return x if isinstance(x, datetime) else datetime.fromisoformat(str(x).replace("Z", "+00:00"))


def _int(x) -> int:
    return int(x)


def _bool(x) -> bool:
    return x if isinstance(x, bool) else str(x).lower() == "true"


# --------------------------------------------------------------------------
# Checks: each one returns a list of violation messages
# --------------------------------------------------------------------------
def check_orders(d: dict) -> list[str]:
    bad: list[str] = []
    stores = {s["store_id"]: s for s in d["stores"]}
    ids = [o["order_id"] for o in d["orders"]]
    if len(ids) != len(set(ids)):
        bad.append("orders: duplicate order_id")
    for o in d["orders"]:
        s = stores.get(o["store_id"])
        if s is None:
            bad.append(f"orders: unknown store {o['store_id']} ({o['order_id']})")
            continue
        if o["currency"] != COUNTRY_CURRENCY[s["country"]]:
            bad.append(f"orders: currency {o['currency']} does not match store country ({o['order_id']})")
        ts = _dt(o["order_ts"])
        if ts.utcoffset() is None:
            bad.append(f"orders: order_ts without offset ({o['order_id']})")
        day = ts.date()
        closing = _date(s["closing_date"])
        if day < _date(s["opening_date"]) or (closing and day > closing):
            bad.append(f"orders: store {s['store_id']} closed on {day} ({o['order_id']})")
    return bad


def check_lines(d: dict) -> list[str]:
    bad: list[str] = []
    orders = {o["order_id"] for o in d["orders"]}
    products = {p["product_id"] for p in d["product_versions"]}
    keys = [(r["order_id"], r["line_id"], r["source_version"]) for r in d["order_lines"]]
    if len(keys) != len(set(keys)):
        bad.append("order_lines: duplicate key")
    for r in d["order_lines"]:
        tag = f"{r['order_id']}/{r['line_id']}"
        if r["order_id"] not in orders:
            bad.append(f"order_lines: order not found ({tag})")
        if r["product_id"] not in products:
            bad.append(f"order_lines: product not found ({tag})")
        qi, qo = _int(r["qty_invoiced"]), _int(r["qty_ordered"])
        if not 0 <= qi <= qo:
            bad.append(f"order_lines: qty_invoiced out of range ({tag})")
        if _dec(r["unit_price_ht"]) <= 0:
            bad.append(f"order_lines: non positive price ({tag})")
        invoiced = r["invoice_ts"] not in (None, "")
        if qi > 0 and (not invoiced or _bool(r["is_cancelled"])):
            bad.append(f"order_lines: invoiced quantity without a valid invoice ({tag})")
        if qi == 0 and (invoiced or _dec(r["line_discount_ht"]) != 0):
            bad.append(f"order_lines: invoice or discount on a non invoiced line ({tag})")
        if invoiced and len(str(r["invoice_ts"])) != 19:
            bad.append(f"order_lines: invoice_ts must be local time without offset ({tag})")
    return bad


def _bases(d: dict) -> dict[str, dict[str, Decimal]]:
    out: dict[str, dict[str, Decimal]] = defaultdict(dict)
    for r in d["order_lines"]:
        out[r["order_id"]][r["line_id"]] = (_int(r["qty_invoiced"]) * _dec(r["unit_price_ht"])
                                            - _dec(r["line_discount_ht"]))
    return out


def check_discounts(d: dict) -> list[str]:
    bad: list[str] = []
    bases = _bases(d)
    for o in d["orders"]:
        disc = _dec(o["order_discount"])
        b = bases.get(o["order_id"], {})
        alloc = allocate(disc, b)
        if sum(alloc.values()) != disc:
            bad.append(f"discounts: allocation does not sum to the order discount ({o['order_id']})")
        if disc > sum((x for x in b.values() if x > 0), Decimal("0")):
            bad.append(f"discounts: discount above the base ({o['order_id']})")
    return bad


def check_returns(d: dict) -> list[str]:
    bad: list[str] = []
    bases = _bases(d)
    discount = {o["order_id"]: _dec(o["order_discount"]) for o in d["orders"]}
    lines = {(r["order_id"], r["line_id"]): r for r in d["order_lines"]}
    per_line: dict[tuple, int] = defaultdict(int)
    for r in d["returns"]:
        key = (r["order_id"], r["line_id"])
        if key not in lines:
            bad.append(f"returns: line not found ({r['return_id']})")
            continue
        ln = lines[key]
        if r["status"] == "ACCEPTED":
            per_line[key] += _int(r["qty_returned"])
        net = bases[key[0]][key[1]] - allocate(discount[key[0]], bases[key[0]])[key[1]]
        if _dec(r["refund_ht"]) <= 0 or _dec(r["refund_ht"]) > net:
            bad.append(f"returns: refund out of range ({r['return_id']})")
        inv = _dt(ln["invoice_ts"])
        if inv is None or _dt(r["return_ts"]).date() <= inv.date():
            bad.append(f"returns: return not after the invoice ({r['return_id']})")
    for key, qty in per_line.items():
        if qty > _int(lines[key]["qty_invoiced"]):
            bad.append(f"returns: returned quantity above invoiced ({key[0]}/{key[1]})")
    return bad


def check_stock(d: dict) -> list[str]:
    bad: list[str] = []
    opening = {(o["store_id"], o["product_id"]): _int(o["opening_qty"]) for o in d["opening_stock"]}
    if len(opening) != len(d["opening_stock"]):
        bad.append("stock: duplicate opening pair")
    ids = [m["movement_id"] for m in d["stock_movements"]]
    if len(ids) != len(set(ids)):
        bad.append("stock: duplicate movement_id")
    by_pair: dict[tuple, list] = defaultdict(list)
    for m in d["stock_movements"]:
        key = (m["store_id"], m["product_id"])
        if key not in opening:
            bad.append(f"stock: movement on a pair without opening stock ({m['movement_id']})")
            continue
        by_pair[key].append((_dt(m["movement_ts"]), m["movement_id"], _int(m["qty_signed"])))
    for key, moves in by_pair.items():
        level = opening[key]
        for _, mid, qty in sorted(moves):
            level += qty
            if level < 0:
                bad.append(f"stock: negative stock after {mid}")
                break
    sold = sum(_int(r["qty_invoiced"]) for r in d["order_lines"])
    out = -sum(_int(m["qty_signed"]) for m in d["stock_movements"] if m["movement_type"] == "SALE")
    if sold != out:
        bad.append(f"stock: sales movements ({out}) differ from invoiced quantity ({sold})")
    return bad


def check_fx(d: dict) -> list[str]:
    bad: list[str] = []
    keys = [(r["currency"], r["rate_date"]) for r in d["fx_rates"]]
    if len(keys) != len(set(keys)):
        bad.append("fx: two rates for the same currency and day")
    days: dict[str, list[date]] = defaultdict(list)
    for r in d["fx_rates"]:
        if r["currency"] == "EUR":
            bad.append("fx: EUR must not have a rate row")
        if _dec(r["eur_per_unit"]) <= 0:
            bad.append(f"fx: non positive rate ({r['currency']} {r['rate_date']})")
        days[r["currency"]].append(_date(r["rate_date"]))
    for cur, ds in days.items():
        ds.sort()
        if (ds[-1] - ds[0]).days + 1 != len(ds):
            bad.append(f"fx: gap in the {cur} rates")
    return bad


def check_products(d: dict) -> list[str]:
    bad: list[str] = []
    versions = [{"product_id": v["product_id"], "effective_from": _date(v["effective_from"]),
                 "effective_to": _date(v["effective_to"])} for v in d["product_versions"]]
    if find_overlaps(versions):
        bad.append("products: overlapping versions")
    if find_gaps(versions):
        bad.append("products: gap between versions")
    open_count: dict[str, int] = defaultdict(int)
    for v in versions:
        open_count[v["product_id"]] += v["effective_to"] is None
    if any(n != 1 for n in open_count.values()):
        bad.append("products: each product must have exactly one open version")
    return bad


def check_customers(d: dict) -> list[str]:
    bad: list[str] = []
    ids = [c["customer_id"] for c in d["crm_customers"]]
    if len(ids) != len(set(ids)):
        bad.append("customers: duplicate customer_id")
    last: dict[str, tuple] = {}
    for e in d["customer_segment_events"]:
        k = (_date(e["effective_from"]), _int(e["source_version"]))
        if e["customer_id"] not in last or k > last[e["customer_id"]][0]:
            last[e["customer_id"]] = (k, e["segment"])
    for c in d["crm_customers"]:
        if c["customer_id"] not in last or last[c["customer_id"]][1] != c["segment"]:
            bad.append(f"customers: CRM segment differs from the last event ({c['customer_id']})")
    return bad


def check_budgets_calendar(d: dict) -> list[str]:
    bad: list[str] = []
    keys = [(b["budget_month"], b["country"], b["channel"], b["family_id"], b["version"]) for b in d["budgets"]]
    if len(keys) != len(set(keys)):
        bad.append("budgets: duplicate grain")
    days = sorted(_date(r["calendar_date"]) for r in d["calendar"])
    if any((b - a) != timedelta(days=1) for a, b in zip(days, days[1:])):
        bad.append("calendar: dates are not contiguous")
    return bad


def _count_rows(path: Path) -> int:
    if path.suffix == ".csv":
        with open(path, encoding="utf-8", newline="") as f:
            return sum(1 for _ in csv.DictReader(f))
    if path.suffix == ".jsonl":
        with open(path, encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())
    return pq.read_table(path).num_rows


def check_manifest(folder: Path) -> list[str]:
    bad: list[str] = []
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    for b in manifest["batches"]:
        path = folder / b["file_path"]
        if not path.exists():
            bad.append(f"manifest: missing file {b['file_path']}")
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != b["checksum"]:
            bad.append(f"manifest: checksum differs for {b['file_path']}")
        if _count_rows(path) != b["rows"]:
            bad.append(f"manifest: row count differs for {b['file_path']}")
    return bad


CHECKS = (check_orders, check_lines, check_discounts, check_returns, check_stock,
          check_fx, check_products, check_customers, check_budgets_calendar)
SOURCES = ("stores", "calendar", "product_versions", "crm_customers", "customer_segment_events",
           "orders", "order_lines", "returns", "opening_stock", "stock_movements", "stock_counts",
           "fx_rates", "budgets", "campaign_spend")


def check_dataset(folder: Path) -> list[str]:
    """All violations of a FULL dataset folder (empty list = clean)."""
    folder = Path(folder)
    problems: list[str] = []
    try:
        data = {name: _read(folder, name) for name in SOURCES}
    except Exception as exc:  # a missing or unreadable file is itself a violation
        return [f"files: cannot read the dataset ({type(exc).__name__}: {exc})"]
    for check in CHECKS:
        try:
            problems += check(data)
        except Exception as exc:
            problems.append(f"{check.__name__}: cannot be evaluated ({type(exc).__name__}: {exc})")
    try:
        problems += check_manifest(folder)
    except Exception as exc:
        problems.append(f"manifest: cannot be evaluated ({type(exc).__name__}: {exc})")
    return problems


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Independent invariants of a written dataset")
    p.add_argument("--dir", required=True)
    a = p.parse_args(argv)
    problems = check_dataset(Path(a.dir))
    if problems:
        print(f"{len(problems)} violation(s):")
        for line in problems[:30]:
            print(f"  - {line}")
        return 1
    print(f"OK: all invariants hold in {a.dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
