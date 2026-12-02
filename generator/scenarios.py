"""Incidents I01-I12 (PDF section 17), each produced as separate CDC batches.

build_incident() starts from the clean dataset (the initial FULL batch B0001_FULL stays in
data/raw/<profile>/clean) and returns an Incident: the incident batches (full-image CDC
events with the mandatory envelope), plus what a correct platform must prove.
write_incident() saves the batches and a manifest.json that includes the expected proof.
The expected block never gives a ready-made SQL fix, only the facts to be found.
"""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from generator.cdc import make_event
from generator.config import COUNTRY_CURRENCY
from generator.contracts import SCHEMA_VERSION, column_names
from generator.manifest import build_manifest, write_manifest
from generator.sales import line_base, order_allocations
from generator.writers import to_text, write_source

UTC = timezone.utc
BASE_BATCH = "B0001_FULL"
CENT = Decimal("0.01")


@dataclass
class Batch:
    batch_id: str
    mode: str                                   # "CDC" or "FULL"
    sources: dict[str, list[dict]]
    ingested_at: datetime
    description: str
    schema_version: str = SCHEMA_VERSION
    file_id: str = ""                           # other file name for a replayed batch
    rename: dict[str, dict[str, str]] = field(default_factory=dict)

    @property
    def tag(self) -> str:
        return self.file_id or self.batch_id


@dataclass
class Incident:
    incident_id: str
    title: str
    situation: str
    proof: str
    batches: list[Batch]
    expected: dict
    actions: list[dict] = field(default_factory=list)


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def _sept(day: int, hour: int = 9) -> datetime:
    return datetime(2026, 9, day, hour, 0, tzinfo=UTC)


def _scaled(value: Decimal, factor: str) -> Decimal:
    return (value * Decimal(factor)).quantize(CENT, rounding=ROUND_HALF_UP)


def _ts_field(source: str) -> str:
    return "recorded_at" if source == "customer_segment_events" else "updated_at"


def _ev(source, row, op, version, batch_id, ingested, event_at=None,
        schema_version=SCHEMA_VERSION, **changes) -> dict:
    """CDC event: full image of `row` with `changes` applied, at version `version`."""
    r = dict(row)
    r.update(changes)
    at = event_at or ingested
    r[_ts_field(source)] = at
    return make_event(source, r, op=op, version=version, batch_id=batch_id,
                      ingested_at=ingested, event_ts=at, schema_version=schema_version)


def _inserts(source: str, rows: list[dict], batch_id: str, ingested: datetime) -> list[dict]:
    return [_ev(source, r, "I", r.get("source_version", 1), batch_id, ingested,
                event_at=r.get(_ts_field(source))) for r in rows]


def _ok_lines(data: dict) -> list[dict]:
    return [ln for ln in data["order_lines"]
            if ln["qty_invoiced"] > 0 and ln["invoice_ts"] is not None and not ln["is_cancelled"]]


def _key(ln: dict) -> dict:
    return {"order_id": ln["order_id"], "line_id": ln["line_id"]}


def _choose(rng: random.Random, data: dict, month=None, min_lines=1, need_discount=False,
            avoid=frozenset()) -> dict:
    """Pick an invoiced line, relaxing the preferences step by step until one exists."""
    ok = _ok_lines(data)
    if not ok:
        raise ValueError("the base dataset has no invoiced line")
    free = [ln for ln in ok if (ln["order_id"], ln["line_id"]) not in avoid] or ok
    count = Counter(ln["order_id"] for ln in ok)
    discount = {o["order_id"]: o["order_discount"] for o in data["orders"]}
    for m, ml, nd in ((month, min_lines, need_discount), (month, min_lines, False),
                      (month, 1, False), (None, 1, False)):
        pool = [ln for ln in free
                if (m is None or (ln["invoice_ts"].year, ln["invoice_ts"].month) == m)
                and count[ln["order_id"]] >= ml
                and (not nd or discount[ln["order_id"]] > 0)]
        if pool:
            return rng.choice(sorted(pool, key=lambda ln: (ln["order_id"], ln["line_id"])))
    raise AssertionError("unreachable")


def _new_orders(data, rng, order_ids, day, *, country=None, product_id=None, customer_id=None):
    """New fully invoiced one-line orders on `day` (September 2026): (orders, lines)."""
    stores = sorted((s for s in data["stores"]
                     if s["closing_date"] is None and (country is None or s["country"] == country)),
                    key=lambda s: s["store_id"])
    products = sorted({v["product_id"] for v in data["product_versions"]})
    orders, lines = [], []
    for oid in order_ids:
        store = rng.choice(stores)
        tz = ZoneInfo(store["timezone"])
        qty = rng.choice([1, 2])
        price = Decimal(str(round(rng.uniform(20, 200), 2))).quantize(CENT)
        order_ts = datetime.combine(day, time(10, 0), tzinfo=tz)
        invoice_ts = datetime.combine(day, time(10, 1))  # local time, no offset
        orders.append({
            "order_id": oid, "source_version": 1, "customer_id": customer_id,
            "store_id": store["store_id"],
            "channel": "WEB" if store["store_id"] == "S05" else "STORE",
            "order_ts": order_ts, "status": "SHIPPED",
            "currency": COUNTRY_CURRENCY[store["country"]], "campaign_id": None,
            "order_discount": Decimal("0.00"), "updated_at": order_ts.astimezone(UTC),
        })
        lines.append({
            "order_id": oid, "line_id": "L1", "source_version": 1,
            "product_id": product_id or rng.choice(products), "qty_ordered": qty,
            "qty_invoiced": qty, "unit_price_ht": price, "line_discount_ht": Decimal("0.00"),
            "invoice_ts": invoice_ts, "is_cancelled": False,
            "updated_at": invoice_ts.replace(tzinfo=tz).astimezone(UTC),
        })
    return orders, lines


def _net_by_currency(orders: list[dict], lines: list[dict]) -> dict[str, str]:
    cur = {o["order_id"]: o["currency"] for o in orders}
    out: dict[str, Decimal] = {}
    for ln in lines:
        out[cur[ln["order_id"]]] = out.get(cur[ln["order_id"]], Decimal("0")) + line_base(ln)
    return {k: str(v) for k, v in sorted(out.items())}


def _sales_batch(batch_id, orders, lines, at, description, **kw) -> Batch:
    return Batch(batch_id, "CDC",
                 {"orders": _inserts("orders", orders, batch_id, at),
                  "order_lines": _inserts("order_lines", lines, batch_id, at)},
                 at, description, **kw)


# --------------------------------------------------------------------------
# Incidents
# --------------------------------------------------------------------------
def _i01(data, rng, params) -> Incident:
    at = _sept(3)
    orders, lines = _new_orders(data, rng, ["O910001", "O910002", "O910003"], date(2026, 9, 2))
    first = _sales_batch("B0002_CDC", orders, lines, at, "September sales batch")
    second = Batch("B0002_CDC", "CDC", first.sources, at,
                   "The same batch loaded a second time (identical file content)",
                   file_id="B0002_CDC_REPLAY")
    return Incident(
        "I01", "Replay",
        "The same sales batch is loaded twice.",
        "Totals and keys stay stable after the second load; the duplicate load is traced.",
        [first, second],
        {"entity_keys": sorted(f"{o['order_id']}" for o in orders),
         "new_orders": 3, "new_lines": 3,
         "net_sales_by_currency": _net_by_currency(orders, lines),
         "replay_file": "B0002_CDC_REPLAY", "identical_to": "B0002_CDC",
         "totals_after_second_load_equal_first": True})


def _i02(data, rng, params) -> Incident:
    ln = _choose(rng, data)
    price, base_v = ln["unit_price_ht"], ln["source_version"]
    p2, p3, p4 = (_scaled(price, f) for f in ("1.01", "1.02", "1.03"))
    at1, at2 = _sept(4), _sept(5)
    day = lambda d: _sept(d, 8)  # noqa: E731
    b1 = Batch("B0002_CDC", "CDC", {"order_lines": [
        _ev("order_lines", ln, "U", base_v + 1, "B0002_CDC", at1, day(1), unit_price_ht=p2),
        _ev("order_lines", ln, "U", base_v + 3, "B0002_CDC", at1, day(3), unit_price_ht=p4),
    ]}, at1, "Versions 2 and 4 of the line")
    b2 = Batch("B0003_CDC", "CDC", {"order_lines": [
        _ev("order_lines", ln, "U", base_v + 2, "B0003_CDC", at2, day(2), unit_price_ht=p3),
    ]}, at2, "Version 3 arrives after version 4")
    return Incident(
        "I02", "Out of order",
        "Update version 4 is received before update version 3.",
        "Version 4 stays the current state; version 3 is archived without overwriting it.",
        [b1, b2],
        {"line": _key(ln), "final_version": base_v + 3, "final_unit_price_ht": str(p4),
         "obsolete_on_arrival": [base_v + 2], "versions_kept_in_bronze": 4})


def _i03(data, rng, params) -> Incident:
    ln = _choose(rng, data, month=(2026, 1), min_lines=2, need_discount=True)
    order = next(o for o in data["orders"] if o["order_id"] == ln["order_id"])
    order_lines = [x for x in data["order_lines"] if x["order_id"] == ln["order_id"]]
    new_price = _scaled(ln["unit_price_ht"], "1.10")
    new_lines = [dict(x, unit_price_ht=new_price) if x["line_id"] == ln["line_id"] else x
                 for x in order_lines]
    before, after = order_allocations(order, order_lines), order_allocations(order, new_lines)
    eligible = [x for x in order_lines if line_base(x) > 0]
    net_b = {x["line_id"]: line_base(x) - before[x["line_id"]] for x in eligible}
    net_a = {x["line_id"]: line_base(x) - after[x["line_id"]]
             for x in new_lines if line_base(x) > 0}
    at = _sept(8)
    batch = Batch("B0002_CDC", "CDC", {"order_lines": [
        _ev("order_lines", ln, "U", ln["source_version"] + 1, "B0002_CDC", at,
            unit_price_ht=new_price)]}, at, "Old invoice line corrected in September")
    month = f"{ln['invoice_ts'].year}-{ln['invoice_ts'].month:02d}"
    return Incident(
        "I03", "Old correction",
        "An old invoice line has its price corrected in September.",
        "Impacts restated for the old month and year comparisons; closing V1 untouched; "
        "V2 explained by this correction.",
        [batch],
        {"line": _key(ln), "closed_month": month, "months_to_restate": [month],
         "closing_v1_must_stay_unchanged": True, "currency": order["currency"],
         "old_unit_price_ht": str(ln["unit_price_ht"]), "new_unit_price_ht": str(new_price),
         "lines_to_reallocate": sorted(net_b),
         "allocation_changed_lines": sorted(k for k in before if before[k] != after[k]),
         "net_before": {k: str(v) for k, v in sorted(net_b.items())},
         "net_after": {k: str(v) for k, v in sorted(net_a.items())},
         "total_delta": str(sum(net_a.values()) - sum(net_b.values()))})


def _i04(data, rng, params) -> Incident:
    at1, at2 = _sept(10), _sept(12)
    orders, lines = _new_orders(data, rng, ["O920001", "O920002"], date(2026, 9, 9),
                                country="FR", product_id="P9001", customer_id="C99001")
    b1 = _sales_batch("B0002_CDC", orders, lines, at1,
                      "Invoices for a product and a customer not yet known")
    pv = {"product_id": "P9001", "effective_from": date(2026, 1, 1), "family_id": "F1",
          "label": "Late product P9001", "unit_cost": Decimal("40.00"), "cost_currency": "EUR",
          "effective_to": None, "updated_at": at2}
    seg = {"event_id": "E990001", "customer_id": "C99001", "segment": "STANDARD",
           "effective_from": date(2026, 8, 1), "source_version": 1, "recorded_at": at2}
    b2 = Batch("B0003_CDC", "CDC", {
        "product_versions": _inserts("product_versions", [pv], "B0003_CDC", at2),
        "customer_segment_events": _inserts("customer_segment_events", [seg], "B0003_CDC", at2),
    }, at2, "The product and the customer finally arrive")
    return Incident(
        "I04", "Late reference data",
        "A product and a customer arrive after the invoices that use them.",
        "Lines are held or linked to a traced unknown member, then resolved without loss.",
        [b1, b2],
        {"unresolved_after_B0002_CDC": {"products": ["P9001"], "customers": ["C99001"]},
         "lines_waiting": 2, "resolved_by": "B0003_CDC",
         "net_sales_eur": _net_by_currency(orders, lines)["EUR"], "rows_lost": 0})


def _version_at(versions, product_id, day):
    found = [v for v in versions if v["product_id"] == product_id and v["effective_from"] <= day
             and (v["effective_to"] is None or day < v["effective_to"])]
    return found[0] if len(found) == 1 else None


def _i05(data, rng, params) -> Incident:
    target = date(2026, 1, 15)
    ok = sorted(_ok_lines(data), key=lambda x: (x["order_id"], x["line_id"]))
    rng.shuffle(ok)
    ok.sort(key=lambda x: 0 if x["invoice_ts"].date() >= target
            and (x["invoice_ts"].year, x["invoice_ts"].month) == (2026, 1) else 1)
    chosen = None
    for ln in ok:
        d = ln["invoice_ts"].date()
        v = _version_at(data["product_versions"], ln["product_id"], d)
        if v is None or not v["effective_from"] < d:
            continue
        retro = target if (d >= target and v["effective_from"] < target
                           and (v["effective_to"] is None or target < v["effective_to"])) else d
        chosen = (ln, v, retro)
        break
    if chosen is None:
        raise ValueError("no product version can be split by a retroactive cost")
    ln, v, retro = chosen
    at = _sept(9)
    new_cost = _scaled(v["unit_cost"], "1.20")
    closed = _ev("product_versions", v, "U", 2, "B0002_CDC", at, effective_to=retro)
    opened = _ev("product_versions", v, "I", 1, "B0002_CDC", at,
                 effective_from=retro, effective_to=v["effective_to"], unit_cost=new_cost)
    end = v["effective_to"]
    impacted = sorted((x["order_id"], x["line_id"]) for x in _ok_lines(data)
                      if x["product_id"] == v["product_id"]
                      and retro <= x["invoice_ts"].date() and (end is None or x["invoice_ts"].date() < end))
    batch = Batch("B0002_CDC", "CDC", {"product_versions": [closed, opened]}, at,
                  "Cost effective on an earlier date arrives late")
    return Incident(
        "I05", "Retroactive history",
        "A product cost effective at an earlier date is received late.",
        "Margin recomputed only for the impacted facts; no gap and no overlap in the history.",
        [batch],
        {"product_id": v["product_id"], "retroactive_effective_date": retro.isoformat(),
         "old_version_from": v["effective_from"].isoformat(),
         "old_version_to": end.isoformat() if end else None,
         "old_unit_cost": str(v["unit_cost"]), "new_unit_cost": str(new_cost),
         "cost_currency": v["cost_currency"], "impacted_line_count": len(impacted),
         "impacted_lines": [{"order_id": o, "line_id": line} for o, line in impacted]})


def _i06(data, rng, params) -> Incident:
    avoid = {(r["order_id"], r["line_id"]) for r in data["returns"]}
    ln = _choose(rng, data, avoid=frozenset(avoid))
    order = next(o for o in data["orders"] if o["order_id"] == ln["order_id"])
    order_lines = [x for x in data["order_lines"] if x["order_id"] == ln["order_id"]]
    net = line_base(ln) - order_allocations(order, order_lines)[ln["line_id"]]
    qty = ln["qty_invoiced"]
    tz = ZoneInfo(next(s["timezone"] for s in data["stores"] if s["store_id"] == order["store_id"]))
    at = _sept(16)
    rows = []
    for n, (day, q, refund) in enumerate(
            ((14, qty, net), (15, 1, (net / qty).quantize(CENT))), start=1):
        ts = datetime.combine(date(2026, 9, day), time(15, 0), tzinfo=tz)
        rows.append({"return_id": f"R91000{n}", "source_version": 1, "order_id": ln["order_id"],
                     "line_id": ln["line_id"], "return_ts": ts, "qty_returned": q,
                     "refund_ht": refund, "restocked": True, "status": "ACCEPTED",
                     "updated_at": ts.astimezone(UTC)})
    batch = Batch("B0002_CDC", "CDC", {"returns": _inserts("returns", rows, "B0002_CDC", at)},
                  at, "Two accepted returns on the same line")
    return Incident(
        "I06", "Excessive return",
        "Two returns together exceed the quantity sold.",
        "Rejection or blocking; no fictitious stock and no undue refund.",
        [batch],
        {"line": _key(ln), "qty_invoiced": qty, "qty_returned_total": qty + 1,
         "net_line_amount": str(net), "refund_total": str(sum(r["refund_ht"] for r in rows)),
         "return_ids": [r["return_id"] for r in rows],
         "must_not_create": ["stock_movement", "refund"]})


def _i07(data, rng, params) -> Incident:
    orders = sorted(data["orders"], key=lambda o: o["order_id"])
    ok = sorted(_ok_lines(data), key=lambda x: (x["order_id"], x["line_id"]))
    if len(orders) < 3 or len(ok) < 5:
        raise ValueError("dataset too small for incident I07")
    picked_orders = rng.sample(orders, 3)
    picked_lines = rng.sample(ok, 5)
    at2, at3, at4 = _sept(11), _sept(12), _sept(13)
    b2 = Batch("B0002_CDC", "CDC", {"orders": [
        _ev("orders", o, "U", o["source_version"] + 1, "B0002_CDC", at2,
            schema_version="1.1", loyalty_points=rng.randint(10, 500))
        for o in picked_orders]}, at2, "Additive change: new nullable column loyalty_points",
        schema_version="1.1")
    b3 = Batch("B0003_CDC", "CDC", {"order_lines": [
        _ev("order_lines", x, "U", x["source_version"] + 1, "B0003_CDC", at3, schema_version="2.0")
        for x in picked_lines[:3]]}, at3,
        "Breaking change: unit_price_ht renamed to unit_price", schema_version="2.0",
        rename={"order_lines": {"unit_price_ht": "unit_price"}})
    b4 = Batch("B0004_CDC", "CDC", {"order_lines": [
        _ev("order_lines", x, "U", x["source_version"] + 1, "B0004_CDC", at4, qty_invoiced="deux")
        for x in picked_lines[3:]]}, at4,
        "Incompatible type: qty_invoiced contains text")
    return Incident(
        "I07", "Schema break",
        "A nullable column is added, then a column is renamed, then a type becomes incompatible.",
        "The compatible addition is processed; the breaks are detected and need a versioned migration.",
        [b2, b3, b4],
        {"B0002_CDC": {"change": "additive_nullable_column", "column": "loyalty_points",
                       "source": "orders", "accepted": True},
         "B0003_CDC": {"change": "renamed_column", "source": "order_lines",
                       "from": "unit_price_ht", "to": "unit_price", "accepted": False,
                       "migration_required": True},
         "B0004_CDC": {"change": "incompatible_type", "source": "order_lines",
                       "column": "qty_invoiced", "bad_value": "deux", "accepted": False}})


def _i08(data, rng, params) -> Incident:
    ln = _choose(rng, data)
    price, v0 = ln["unit_price_ht"], ln["source_version"]
    a1, a2 = _sept(14), _sept(17)
    p = {k: _scaled(price, f) for k, f in (("2", "1.01"), ("3", "1.02"), ("4", "1.03"), ("6", "1.05"))}
    b1 = Batch("B0002_CDC", "CDC", {"order_lines": [
        _ev("order_lines", ln, "U", v0 + 1, "B0002_CDC", a1, _sept(10), unit_price_ht=p["2"]),
        _ev("order_lines", ln, "U", v0 + 2, "B0002_CDC", a1, _sept(11), unit_price_ht=p["3"]),
        _ev("order_lines", ln, "U", v0 + 3, "B0002_CDC", a1, _sept(12), unit_price_ht=p["4"]),
        _ev("order_lines", ln, "D", v0 + 4, "B0002_CDC", a1, _sept(13), unit_price_ht=p["4"]),
    ]}, a1, "Versions 2-4 then a delete (tombstone) at version 5")
    b2 = Batch("B0003_CDC", "CDC", {"order_lines": [
        _ev("order_lines", ln, "I", v0 + 5, "B0003_CDC", a2, _sept(16), unit_price_ht=p["6"]),
    ]}, a2, "Reactivation at version 6")
    return Incident(
        "I08", "Delete and reactivation",
        "A line is deleted at version 5, then inserted again at version 6.",
        "Correct business effects; history and traceability are kept.",
        [b1, b2],
        {"line": _key(ln), "entity_key": f"{ln['order_id']}|{ln['line_id']}",
         "after_B0002_CDC": {"present": False, "last_version": v0 + 4},
         "after_B0003_CDC": {"present": True, "version": v0 + 5, "unit_price_ht": str(p["6"])},
         "versions_in_bronze": 6})


def _i09(data, rng, params) -> Incident:
    day = date(2026, 9, 15)
    at = _sept(18)
    ch_o, ch_l = _new_orders(data, rng, ["O930001", "O930002"], day, country="CH")
    fr_o, fr_l = _new_orders(data, rng, ["O930003"], day, country="FR")
    orders, lines = ch_o + fr_o, ch_l + fr_l
    chf_rates = [r["rate_date"] for r in data["fx_rates"] if r["currency"] == "CHF"]
    last = max(chf_rates)
    batch = _sales_batch("B0002_CDC", orders, lines, at, "September sales, including CHF invoices")
    return Incident(
        "I09", "Missing rate",
        "CHF invoices have no authorized rate in the 7-day lookback window.",
        "The unvalued amount stays visible and the certification of the affected scope is blocked.",
        [batch],
        {"unvalued": {"currency": "CHF", "orders": [o["order_id"] for o in ch_o],
                      "source_amount": _net_by_currency(ch_o, ch_l)["CHF"],
                      "invoice_date": day.isoformat(),
                      "last_available_rate": last.isoformat(),
                      "days_since_last_rate": (day - last).days, "max_lookback_days": 7},
         "valued": {"currency": "EUR", "orders": [o["order_id"] for o in fr_o],
                    "source_amount": _net_by_currency(fr_o, fr_l)["EUR"]},
         "certification": "blocked for the CH scope of 2026-09"})


def _i10(data, rng, params) -> Incident:
    at2, at3 = _sept(20), _sept(21)
    o2, l2 = _new_orders(data, rng, ["O940001", "O940002", "O940003"], date(2026, 9, 19))
    b2 = _sales_batch("B0002_CDC", o2, l2, at2, "First batch of the run")
    o3, l3 = _new_orders(data, rng, ["O940004", "O940005"], date(2026, 9, 20))
    b3 = _sales_batch("B0003_CDC", o3, l3, at3, "Second batch of the run (the run stops here)")
    return Incident(
        "I10", "Partial failure",
        "The run stops after ingestion and before the end of the transformations.",
        "Safe resume from an explicit point; no mixed publication.",
        [b2, b3],
        {"stops_after": {"batch_id": "B0003_CDC", "stage": "after_ingestion_before_transformations"},
         "orders_in_failed_run": [o["order_id"] for o in o2 + o3],
         "safe_resume_from": "transformations of B0003_CDC",
         "last_certified_publication_must_stay_visible": True},
        actions=[{"type": "stop_run", "after_stage": "ingestion", "batch_id": "B0003_CDC"}])


def _i11(data, rng, params) -> Incident:
    ok = _ok_lines(data)
    cust = {o["order_id"]: o["customer_id"] for o in data["orders"] if o["customer_id"]}
    lines_of = Counter(cust[ln["order_id"]] for ln in ok if ln["order_id"] in cust)
    crm = {c["customer_id"]: c for c in data["crm_customers"]}
    by_country: dict[str, list[str]] = {}
    for cid in sorted(lines_of):
        by_country.setdefault(crm[cid]["country"], []).append(cid)
    countries = sorted(c for c, v in by_country.items() if len(v) >= 2)
    if not countries:
        raise ValueError("no two buying customers of the same country")
    a, b = rng.sample(by_country[rng.choice(countries)], 2)
    at = _sept(22)
    row = {"source_customer_id": a, "canonical_customer_id": b,
           "valid_from": min(crm[a]["signup_date"], crm[b]["signup_date"]),
           "map_version": 1, "recorded_at": at}
    batch = Batch("B0002_FULL", "FULL", {"customer_merge_map": [row]}, at,
                  "New versioned merge map (contract change introduced by this incident)")
    return Incident(
        "I11", "Customer merge",
        "A mapping A -> B is added late.",
        "Cohorts and unique customers are corrected; revenue stays unchanged.",
        [batch],
        {"source_customer_id": a, "canonical_customer_id": b,
         "valid_from": row["valid_from"].isoformat(), "map_version": 1,
         "identified_buyers_before": len(lines_of), "identified_buyers_after": len(lines_of) - 1,
         "net_sales_unchanged": True, "invoiced_lines_moved": lines_of[a],
         "contract_change": "new source customer_merge_map"})


def _i12(data, rng, params) -> Incident:
    action = {"type": "rename_mart_column", "mart": params.get("mart", "mart_kpi_monthly"),
              "column": params.get("column", "ca_net_eur"),
              "new_name": params.get("new_name", "ca_net_eur_v2")}
    return Incident(
        "I12", "Broken measure",
        "A column of a certified mart is renamed or removed.",
        "Consumer tests fail; Power BI and dbt Charts are not certified.",
        [],
        {"mart_change": f"{action['mart']}.{action['column']} -> {action['new_name']}",
         "consumers_that_must_fail": ["power_bi", "dbt_charts"], "certification": "blocked"},
        actions=[action])


BUILDERS = {f"I{n:02d}": fn for n, fn in enumerate(
    (_i01, _i02, _i03, _i04, _i05, _i06, _i07, _i08, _i09, _i10, _i11, _i12), start=1)}


def build_incident(incident_id: str, data: dict, seed: int = 42, params: dict | None = None) -> Incident:
    if incident_id not in BUILDERS:
        raise KeyError(f"unknown incident: {incident_id}")
    rng = random.Random(f"{seed}:{incident_id}")
    return BUILDERS[incident_id](data, rng, params or {})


def write_incident(incident: Incident, out_dir: Path, seed: int = 42, profile: str = "STANDARD",
                   base_batch: str = BASE_BATCH) -> Path:
    """Write the incident batches and the manifest (with the expected proof). Returns its path."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results, owners = [], []
    for b in incident.batches:
        for source, rows in b.sources.items():
            known = set(column_names(source))
            extras: list[str] = []
            for r in rows:
                extras += [k for k in r if k not in known and k not in extras]
            info = write_source(source, rows, out_dir, b.tag, extra_columns=extras,
                                rename_columns=b.rename.get(source))
            info["mode"] = b.mode
            results.append(info)
            owners.append(b)
    manifest = build_manifest(results, seed, profile, incident.incident_id)
    for entry, b in zip(manifest["batches"], owners):
        entry["schema_version"] = b.schema_version
        entry["ingested_at"] = to_text(b.ingested_at)
        entry["description"] = b.description
    manifest["incident"] = {"id": incident.incident_id, "title": incident.title,
                            "situation": incident.situation, "proof": incident.proof}
    manifest["base_batch"] = base_batch
    manifest["expected"] = incident.expected
    manifest["actions"] = incident.actions
    return write_manifest(manifest, out_dir)
