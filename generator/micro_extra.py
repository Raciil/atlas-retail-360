"""MICRO extra cases T11-T16 (the six group-designed oracle cases of PDF section 18).

Same conventions as generator/micro.py: each case is {source_name: [rows]}.
CDC rows carry an extra `op` column (I/U/D); extra columns are allowed by the contracts.
"""
from __future__ import annotations

from datetime import date, datetime

from generator.micro import UTC, _empty, _line, _order, _pv

EXTRA_CASE_IDS = tuple(f"T{n:02d}" for n in range(11, 17))
CLOSING_DATE = datetime(2026, 2, 15, 0, 0, tzinfo=UTC)  # January closing: what was known then


def _t11():  # rounding: 3 equal bases, discount 10 -> leftover cent goes to "L10" (text order)
    c = _empty()
    c["orders"] = [_order("O11", discount="10")]
    c["order_lines"] = [_line("O11", lid, "P11", 1, "100") for lid in ("L2", "L10", "L9")]
    c["product_versions"] = [_pv("P11", "50")]
    return c


def _event(event_id, segment, effective_from, version, recorded_at):
    return {"event_id": event_id, "customer_id": "C12", "segment": segment,
            "effective_from": effective_from, "source_version": version,
            "recorded_at": recorded_at}


def _t12():  # customer becomes GOLD on 2026-01-15, in the middle of the month
    c = _empty()
    day_a, day_b = date(2026, 1, 10), date(2026, 1, 20)
    c["customer_segment_events"] = [
        _event("E1", "STANDARD", date(2025, 6, 1), 1, datetime(2025, 6, 1, 8, 0, tzinfo=UTC)),
        _event("E2", "GOLD", date(2026, 1, 15), 2, datetime(2026, 1, 16, 8, 0, tzinfo=UTC)),
    ]
    c["crm_customers"] = [{
        "customer_id": "C12", "country": "FR", "segment": "GOLD",
        "signup_date": date(2025, 6, 1), "email_synthetic": "c12@example.test",
        "updated_at": datetime(2026, 1, 16, 8, 0, tzinfo=UTC),
    }]
    o1, o2 = _order("O12A", day=day_a), _order("O12B", day=day_b)
    o1["customer_id"] = o2["customer_id"] = "C12"
    c["orders"] = [o1, o2]
    c["order_lines"] = [_line("O12A", "L1", "P12", 1, "100", day=day_a),
                        _line("O12B", "L1", "P12", 1, "100", day=day_b)]
    c["product_versions"] = [_pv("P12", "40")]
    return c


def _t13():  # L1: 3 ordered, 2 invoiced; L2: ordered, never invoiced; order discount 6
    c = _empty()
    c["orders"] = [_order("O13", discount="6")]
    l1 = _line("O13", "L1", "P13", 3, "50")
    l1["qty_invoiced"] = 2
    l2 = _line("O13", "L2", "P13", 1, "50")
    l2["qty_invoiced"] = 0
    l2["invoice_ts"] = None
    c["order_lines"] = [l1, l2]
    c["product_versions"] = [_pv("P13", "30")]
    return c


def _t14():  # two versions of P14 overlap from 2026-01-15 to 2026-02-01; sale on 2026-01-20
    c = _empty()
    day = date(2026, 1, 20)
    c["orders"] = [_order("O14", day=day)]
    c["order_lines"] = [_line("O14", "L1", "P14", 1, "100", day=day)]
    c["product_versions"] = [_pv("P14", "40", end=date(2026, 2, 1)),
                             _pv("P14", "50", start=date(2026, 1, 15))]
    return c


def _t15():  # one line: v1 insert, v5 delete arrives BEFORE v4, then v6 re-insert
    c = _empty()
    c["orders"] = [_order("O15")]
    rows = []
    for version, op, price in ((1, "I", "100"), (5, "D", "120"), (4, "U", "120"), (6, "I", "130")):
        ln = _line("O15", "L1", "P15", 1, price, version=version)
        ln["op"] = op
        rows.append(ln)
    c["order_lines"] = rows
    c["product_versions"] = [_pv("P15", "50")]
    return c


def _t16():  # January invoice closed at 200, corrected to 180 in September
    c = _empty()
    c["orders"] = [_order("O16")]
    v1 = _line("O16", "L1", "P16", 2, "100")
    v2 = _line("O16", "L1", "P16", 2, "90", version=2)
    v2["updated_at"] = datetime(2026, 9, 5, 8, 0, tzinfo=UTC)
    c["order_lines"] = [v1, v2]
    c["product_versions"] = [_pv("P16", "40")]
    return c


def build_micro_extra() -> dict[str, dict[str, list[dict]]]:
    """{case_id: {source_name: [rows]}} for T11..T16."""
    builders = {"T11": _t11, "T12": _t12, "T13": _t13, "T14": _t14, "T15": _t15, "T16": _t16}
    return {cid: builders[cid]() for cid in EXTRA_CASE_IDS}
