"""Anomalies: registry of 15 anomaly types and the injector that builds the perturbed dataset.

The clean dataset is never modified: inject() returns a perturbed copy plus a log of what
was injected, where, and with which key. The log never contains the correction.
Severities follow PDF section 13: CRITIQUE / ERREUR LIGNE / AVERTISSEMENT.
Rows added by CDC-like anomalies carry an extra `op` column (empty = insert/update);
the additive schema change adds a `return_reason` column to `returns`.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from generator.contracts import column_names, get_contract
from generator.writers import write_source

UTC = timezone.utc
CRITICAL, ROW_ERROR, WARNING = "CRITIQUE", "ERREUR LIGNE", "AVERTISSEMENT"
SEVERITIES = (CRITICAL, ROW_ERROR, WARNING)

# (id, type, source, severity, what is injected)
ANOMALY_TYPES = (
    ("A01", "exact_duplicate", "orders", WARNING, "same order row written twice"),
    ("A02", "conflicting_duplicate", "orders", CRITICAL, "same key and version, different payload"),
    ("A03", "null_key", "order_lines", ROW_ERROR, "order line with an empty order_id"),
    ("A04", "invalid_date", "order_lines", ROW_ERROR, "impossible invoice date"),
    ("A05", "malformed_amount", "order_lines", ROW_ERROR, "unit price that is not a number"),
    ("A06", "missing_reference", "order_lines", WARNING, "product id absent from the catalog"),
    ("A07", "unknown_currency", "orders", ROW_ERROR, "order in a currency without any rate"),
    ("A08", "missing_fx_rate", "fx_rates", CRITICAL, "twelve consecutive days of CHF rates removed"),
    ("A09", "late_event", "order_lines", WARNING, "January invoice corrected in September"),
    ("A10", "out_of_order", "order_lines", WARNING, "version 3 written before version 2"),
    ("A11", "deletion", "order_lines", WARNING, "tombstone (op D) on an invoiced line"),
    ("A12", "reactivation", "order_lines", WARNING, "delete (D) then insert (I) with a higher version"),
    ("A13", "schema_change", "returns", WARNING, "new nullable column return_reason on the last rows"),
    ("A14", "excessive_return", "returns", CRITICAL, "returned quantity above the invoiced quantity"),
    ("A15", "negative_stock", "stock_movements", WARNING, "large negative adjustment"),
)
REGISTRY = {
    t: {"id": i, "source": s, "severity": sev, "description": d}
    for i, t, s, sev, d in ANOMALY_TYPES
}

LATE_TS = datetime(2026, 9, 5, 8, 0, tzinfo=UTC)
FX_GAP_START = date(2026, 1, 2)
FX_GAP_DAYS = 12


def _price(value: Decimal, factor: str) -> Decimal:
    return (value * Decimal(factor)).quantize(Decimal("0.01"))


def inject(data: dict[str, list[dict]], seed: int = 42) -> tuple[dict[str, list[dict]], list[dict]]:
    """Return (perturbed copy of data, anomaly log). `data` itself is never modified."""
    rng = random.Random(f"{seed}:anomalies")
    out = {name: list(rows) for name, rows in data.items()}
    log: list[dict] = []

    def record(atype: str, key: dict, injected: str) -> None:
        meta = REGISTRY[atype]
        log.append({"anomaly_id": meta["id"], "type": atype, "source": meta["source"],
                    "severity": meta["severity"], "key": key, "injected": injected})

    orders, lines = data["orders"], data["order_lines"]
    ok = [ln for ln in lines
          if ln["qty_invoiced"] > 0 and ln["invoice_ts"] is not None and not ln["is_cancelled"]]
    if len(orders) < 2 or len(ok) < 4 or not data["stock_movements"]:
        raise ValueError("dataset too small to inject the 15 anomaly types")

    order_by_id = {o["order_id"]: o for o in orders}
    store_of = {o["order_id"]: o["store_id"] for o in orders}
    tz_of = {s["store_id"]: ZoneInfo(s["timezone"]) for s in data["stores"]}
    jan = [ln for ln in ok if (ln["invoice_ts"].year, ln["invoice_ts"].month) == (2026, 1)]
    pool = jan if len(jan) >= 4 else ok
    late_ln, ooo_ln, del_ln, react_ln = rng.sample(pool, 4)

    # A01 exact duplicate
    o = rng.choice(orders)
    out["orders"].append(dict(o))
    record("exact_duplicate", {"order_id": o["order_id"], "source_version": o["source_version"]},
           "second identical copy of the order row")

    # A02 conflicting duplicate
    o2 = rng.choice([x for x in orders if x["order_id"] != o["order_id"]])
    bad = dict(o2)
    bad["status"] = "CONFIRMED" if o2["status"] != "CONFIRMED" else "SHIPPED"
    out["orders"].append(bad)
    record("conflicting_duplicate", {"order_id": o2["order_id"], "source_version": o2["source_version"]},
           "second row with the same key and version but a different status")

    # A03-A06 bad order lines (new rows, the clean lines stay untouched)
    def bad_line(line_id: str, **changes) -> dict:
        row = dict(rng.choice(ok))
        row["line_id"] = line_id
        row.update(changes)
        out["order_lines"].append(row)
        return row

    row = bad_line("L94", order_id=None)
    record("null_key", {"order_id": None, "line_id": "L94"}, "order line without order_id")
    row = bad_line("L91", invoice_ts="2026-02-30T10:15:00")
    record("invalid_date", {"order_id": row["order_id"], "line_id": "L91"}, "invoice_ts 2026-02-30")
    row = bad_line("L92", unit_price_ht="12,5O")
    record("malformed_amount", {"order_id": row["order_id"], "line_id": "L92"}, "unit_price_ht '12,5O'")
    row = bad_line("L93", product_id="P9999")
    record("missing_reference", {"order_id": row["order_id"], "line_id": "L93"}, "product P9999")

    # A07 unknown currency: a new order with one line, currency USD
    base_ln = rng.choice(ok)
    bad_order = dict(order_by_id[base_ln["order_id"]])
    bad_order.update(order_id="O900001", currency="USD")
    bad_order_line = dict(base_ln)
    bad_order_line.update(order_id="O900001", line_id="L1")
    out["orders"].append(bad_order)
    out["order_lines"].append(bad_order_line)
    record("unknown_currency", {"order_id": "O900001", "currency": "USD"}, "order in USD")

    # A08 missing fx rate: no CHF rate for 12 consecutive days
    gap_end = FX_GAP_START + timedelta(days=FX_GAP_DAYS - 1)
    kept = [r for r in out["fx_rates"]
            if not (r["currency"] == "CHF" and FX_GAP_START <= r["rate_date"] <= gap_end)]
    out["fx_rates"] = kept
    record("missing_fx_rate",
           {"currency": "CHF", "from": FX_GAP_START.isoformat(), "to": gap_end.isoformat(),
            "rows_removed": len(data["fx_rates"]) - len(kept)},
           "CHF rates removed for the whole window")

    # A09 late event
    v2 = dict(late_ln)
    v2["source_version"] = late_ln["source_version"] + 1
    v2["unit_price_ht"] = _price(late_ln["unit_price_ht"], "1.10")
    v2["updated_at"] = LATE_TS
    out["order_lines"].append(v2)
    record("late_event", {"order_id": late_ln["order_id"], "line_id": late_ln["line_id"],
                          "source_version": v2["source_version"]},
           "new version of an old invoice line arriving months later")

    # A10 out of order: version +2 is written before version +1
    base_v = ooo_ln["source_version"]
    first = dict(ooo_ln)
    first.update(source_version=base_v + 2, unit_price_ht=_price(ooo_ln["unit_price_ht"], "1.05"),
                 updated_at=datetime(2026, 9, 10, 9, 0, tzinfo=UTC))
    second = dict(ooo_ln)
    second.update(source_version=base_v + 1, unit_price_ht=_price(ooo_ln["unit_price_ht"], "1.02"),
                  updated_at=datetime(2026, 9, 10, 8, 0, tzinfo=UTC))
    out["order_lines"].extend([first, second])
    record("out_of_order", {"order_id": ooo_ln["order_id"], "line_id": ooo_ln["line_id"],
                            "source_versions_in_file_order": [base_v + 2, base_v + 1]},
           "higher version written before the lower one")

    # A11 deletion
    tomb = dict(del_ln)
    tomb.update(source_version=del_ln["source_version"] + 1, op="D",
                updated_at=datetime(2026, 9, 12, 8, 0, tzinfo=UTC))
    out["order_lines"].append(tomb)
    record("deletion", {"order_id": del_ln["order_id"], "line_id": del_ln["line_id"],
                        "source_version": tomb["source_version"]}, "tombstone on the line")

    # A12 reactivation: D then I with a higher version
    rv = react_ln["source_version"]
    dele = dict(react_ln)
    dele.update(source_version=rv + 1, op="D", updated_at=datetime(2026, 9, 12, 9, 0, tzinfo=UTC))
    back = dict(react_ln)
    back.update(source_version=rv + 2, op="I", updated_at=datetime(2026, 9, 13, 8, 0, tzinfo=UTC))
    out["order_lines"].extend([dele, back])
    record("reactivation", {"order_id": react_ln["order_id"], "line_id": react_ln["line_id"],
                            "source_versions": [rv + 1, rv + 2]}, "line deleted then inserted again")

    # A14 excessive return (before A13, so that returns is never empty)
    r_ln = rng.choice(ok)
    sid = store_of[r_ln["order_id"]]
    ts = datetime.combine(r_ln["invoice_ts"].date() + timedelta(days=3), time(12, 0), tzinfo=tz_of[sid])
    out["returns"].append({
        "return_id": "R900001", "source_version": 1, "order_id": r_ln["order_id"],
        "line_id": r_ln["line_id"], "return_ts": ts, "qty_returned": r_ln["qty_invoiced"] + 2,
        "refund_ht": r_ln["qty_invoiced"] * r_ln["unit_price_ht"] + Decimal("50.00"),
        "restocked": True, "status": "ACCEPTED", "updated_at": ts.astimezone(UTC),
    })
    record("excessive_return", {"return_id": "R900001", "order_id": r_ln["order_id"],
                                "line_id": r_ln["line_id"]}, "returned quantity above invoiced quantity")

    # A13 schema change: additive nullable column on the last returns rows
    n = min(5, len(out["returns"]))
    first_idx = len(out["returns"]) - n
    for i in range(first_idx, len(out["returns"])):
        row = dict(out["returns"][i])
        row["return_reason"] = "DEFECTIVE"
        out["returns"][i] = row
    record("schema_change", {"source": "returns", "added_column": "return_reason",
                             "first_return_id": out["returns"][first_idx]["return_id"], "rows": n},
           "nullable column appears in the last rows of the file")

    # A15 negative stock
    m = rng.choice(data["stock_movements"])
    mts = datetime(2026, 8, 31, 12, 0, tzinfo=tz_of[m["store_id"]])
    out["stock_movements"].append({
        "movement_id": "M9000001", "source_version": 1, "product_id": m["product_id"],
        "store_id": m["store_id"], "movement_ts": mts, "movement_type": "ADJUSTMENT",
        "qty_signed": -500, "related_order_id": None, "related_return_id": None,
        "updated_at": mts.astimezone(UTC),
    })
    record("negative_stock", {"movement_id": "M9000001", "product_id": m["product_id"],
                              "store_id": m["store_id"]}, "adjustment of -500 units")

    log.sort(key=lambda e: e["anomaly_id"])
    return out, log


def write_perturbed(data: dict[str, list[dict]], out_dir: Path, batch_id: str = "B0001_FULL") -> list[dict]:
    """Write all sources; columns beyond the contract (op, return_reason) are written too."""
    results = []
    for name, rows in data.items():
        extras: list[str] = []
        if get_contract(name).fmt != "parquet":
            base = set(column_names(name))
            for r in rows:
                for k in r:
                    if k not in base and k not in extras:
                        extras.append(k)
        results.append(write_source(name, rows, out_dir, batch_id, extra_columns=extras))
    return results
