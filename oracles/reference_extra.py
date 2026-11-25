"""Independent oracle for MICRO cases T11-T16.

Imports only oracles.reference_calc (also independent), never anything from generator/.
"""
from __future__ import annotations

from decimal import Decimal

from oracles.reference_calc import evaluate


def segment_at(events: list[dict], customer_id: str, day):
    """Segment valid on `day`: latest event with effective_from <= day (business validity)."""
    valid = [e for e in events if e["customer_id"] == customer_id and e["effective_from"] <= day]
    if not valid:
        return None
    return max(valid, key=lambda e: (e["effective_from"], e["source_version"]))["segment"]


def _sub_case(case: dict, order_id: str) -> dict:
    sub = dict(case)
    sub["orders"] = [o for o in case["orders"] if o["order_id"] == order_id]
    sub["order_lines"] = [ln for ln in case["order_lines"] if ln["order_id"] == order_id]
    sub["returns"] = [r for r in case["returns"] if r["order_id"] == order_id]
    return sub


def sales_by_segment(case: dict, mode: str) -> dict:
    """CA per segment. 'historical' = segment valid on the sale day; 'current' = CRM segment."""
    current = {c["customer_id"]: c["segment"] for c in case["crm_customers"]}
    out: dict = {}
    for order in {o["order_id"]: o for o in case["orders"]}.values():
        lines = [ln for ln in case["order_lines"]
                 if ln["order_id"] == order["order_id"] and ln["invoice_ts"] is not None]
        if not lines:
            continue
        ca = evaluate(_sub_case(case, order["order_id"]))["sales_ca"]
        day = min(ln["invoice_ts"].date() for ln in lines)
        if mode == "historical":
            seg = segment_at(case["customer_segment_events"], order["customer_id"], day)
        else:
            seg = current.get(order["customer_id"])
        out[seg] = out.get(seg, Decimal("0.00")) + ca
    return out


def find_overlaps(versions: list[dict]) -> list[dict]:
    """Periods where two versions of the same product are valid at once ([from, to[)."""
    by_product: dict = {}
    for v in versions:
        by_product.setdefault(v["product_id"], []).append(v)
    out = []
    for pid, vs in sorted(by_product.items()):
        vs = sorted(vs, key=lambda v: v["effective_from"])
        for i, a in enumerate(vs):
            for b in vs[i + 1:]:
                start = max(a["effective_from"], b["effective_from"])
                ends = [x for x in (a["effective_to"], b["effective_to"]) if x is not None]
                end = min(ends) if ends else None
                if end is None or start < end:
                    out.append({"product_id": pid, "from": start.isoformat(),
                                "to": end.isoformat() if end else None})
    return out


def find_gaps(versions: list[dict]) -> list[dict]:
    """Periods with no valid version between two consecutive versions of a product."""
    by_product: dict = {}
    for v in versions:
        by_product.setdefault(v["product_id"], []).append(v)
    out = []
    for pid, vs in sorted(by_product.items()):
        vs = sorted(vs, key=lambda v: v["effective_from"])
        for a, b in zip(vs, vs[1:]):
            if a["effective_to"] is not None and a["effective_to"] < b["effective_from"]:
                out.append({"product_id": pid, "from": a["effective_to"].isoformat(),
                            "to": b["effective_from"].isoformat()})
    return out


def evaluate_safe(case: dict) -> dict:
    """Like evaluate, but an ambiguous product version blocks valuation instead of crashing."""
    try:
        return {"blocked": False, **evaluate(case)}
    except ValueError as exc:
        return {"blocked": True, "reason": str(exc)}


def evaluate_cdc(case: dict, max_version: int | None = None) -> dict:
    """State machine per line: highest source_version wins; op D means the line is deleted."""
    latest: dict = {}
    for r in case["order_lines"]:
        if max_version is not None and r["source_version"] > max_version:
            continue
        key = (r["order_id"], r["line_id"])
        if key not in latest or r["source_version"] > latest[key]["source_version"]:
            latest[key] = r
    alive = [r for r in latest.values() if r.get("op", "I") != "D"]
    sub = dict(case)
    sub["order_lines"] = alive
    result = evaluate(sub)
    result["active"] = bool(alive)
    return result


def closure_versions(case: dict, as_of) -> dict:
    """V1 = what was known at `as_of` (closing); V2 = everything known today."""
    v1_case = dict(case)
    v1_case["order_lines"] = [r for r in case["order_lines"] if r["updated_at"] <= as_of]
    v1, v2 = evaluate(v1_case), evaluate(case)
    return {"v1": v1, "v2": v2, "ca_diff": v2["sales_ca"] - v1["sales_ca"]}
