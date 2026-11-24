"""Independent oracle for the MICRO cases (PDF section 18).

Deliberately imports NOTHING from generator/: own simple code, exact Fractions
for the discount split. If production code is wrong, comparing against this
file (and against expected_micro.json) reveals it.
Note: allocations are keyed by line_id only (fine for single-order cases).
"""
from __future__ import annotations

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from zoneinfo import ZoneInfo

ZERO = Decimal("0.00")
LOOKBACK_DAYS = 7


def q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def allocate(order_discount: Decimal, bases: dict[str, Decimal]) -> dict[str, Decimal]:
    """Split the order discount pro rata to positive bases (exact, then 2 decimals).

    Leftover cents go to the highest base, then the smallest line_id.
    """
    out = {lid: ZERO for lid in bases}
    eligible = {lid: b for lid, b in bases.items() if b > 0}
    if order_discount == 0 or not eligible:
        return out
    total = sum(eligible.values())
    for lid, b in eligible.items():
        exact = Fraction(order_discount) * Fraction(b) / Fraction(total)
        out[lid] = q2(Decimal(exact.numerator) / Decimal(exact.denominator))
    target = min(eligible, key=lambda lid: (-eligible[lid], lid))
    out[target] += order_discount - sum(out.values())
    return out


def fx_rate(rates: list[dict], currency: str, day):
    """EUR = 1; else latest rate in [day-7, day]; None when none is allowed."""
    if currency == "EUR":
        return Decimal("1")
    usable = [r for r in rates
              if r["currency"] == currency
              and day - timedelta(days=LOOKBACK_DAYS) <= r["rate_date"] <= day]
    if not usable:
        return None
    return max(usable, key=lambda r: r["rate_date"])["eur_per_unit"]


def valid_version(versions: list[dict], product_id: str, day) -> dict:
    """The single product version valid on `day` ([from, to[)."""
    found = [v for v in versions
             if v["product_id"] == product_id and v["effective_from"] <= day
             and (v["effective_to"] is None or day < v["effective_to"])]
    if len(found) != 1:
        raise ValueError(f"{len(found)} versions of {product_id} valid on {day}")
    return found[0]


def _latest(rows: list[dict], key_fields: tuple[str, ...]) -> dict:
    best: dict = {}
    for r in rows:
        k = tuple(r[f] for f in key_fields)
        if k not in best or r["source_version"] > best[k]["source_version"]:
            best[k] = r
    return best


def current_prices(order_lines: list[dict]) -> dict:
    """CDC rule: the highest source_version wins, whatever the arrival order."""
    return {k: r["unit_price_ht"] for k, r in _latest(order_lines, ("order_id", "line_id")).items()}


def evaluate(case: dict) -> dict:
    """Sales / returns / cumulative revenue, cost and margin of one MICRO case."""
    lines = _latest(case["order_lines"], ("order_id", "line_id"))
    orders = {k[0]: o for k, o in _latest(case["orders"], ("order_id",)).items()}
    by_order: dict[str, list[dict]] = {}
    for key in sorted(lines):
        by_order.setdefault(key[0], []).append(lines[key])

    sales_ca = sales_cost = return_ca = return_cost = ZERO
    anomalies, quarantined, allocations, valued = [], [], {}, {}

    for oid, order_lines in by_order.items():
        order = orders[oid]
        eligible = []
        for ln in order_lines:
            if ln["is_cancelled"] and ln["qty_invoiced"] > 0:
                anomalies.append("cancelled_but_invoiced")
            if ln["qty_invoiced"] > 0 and not ln["is_cancelled"] and ln["invoice_ts"] is not None:
                eligible.append(ln)
        bases = {ln["line_id"]: ln["qty_invoiced"] * ln["unit_price_ht"] - ln["line_discount_ht"]
                 for ln in eligible}
        alloc = allocate(order["order_discount"], bases)
        allocations.update(alloc)

        for ln in eligible:
            day = ln["invoice_ts"].date()
            net = bases[ln["line_id"]] - alloc[ln["line_id"]]
            rate = fx_rate(case["fx_rates"], order["currency"], day)
            version = valid_version(case["product_versions"], ln["product_id"], day)
            cost_rate = fx_rate(case["fx_rates"], version["cost_currency"], day)
            if rate is None or cost_rate is None:
                quarantined.append({"order_id": oid, "line_id": ln["line_id"],
                                    "source_amount": net, "currency": order["currency"]})
                continue
            per_unit = version["unit_cost"] * cost_rate
            sales_ca += q2(net * rate)
            sales_cost += q2(ln["qty_invoiced"] * per_unit)
            valued[(oid, ln["line_id"])] = (rate, per_unit)

    for r in case["returns"]:
        key = (r["order_id"], r["line_id"])
        if r["status"] != "ACCEPTED" or key not in valued:
            continue
        rate, per_unit = valued[key]
        return_ca -= q2(r["refund_ht"] * rate)          # original sale rate
        if r["restocked"]:
            return_cost -= q2(r["qty_returned"] * per_unit)  # original unit cost

    return {
        "allocations": allocations,
        "sales_ca": sales_ca, "sales_cost": sales_cost, "sales_margin": sales_ca - sales_cost,
        "return_ca": return_ca, "return_cost": return_cost, "return_margin": return_ca - return_cost,
        "cumul_ca": sales_ca + return_ca, "cumul_cost": sales_cost + return_cost,
        "cumul_margin": (sales_ca + return_ca) - (sales_cost + return_cost),
        "anomalies": anomalies, "quarantined": quarantined,
        "quarantined_source_amount": sum((q["source_amount"] for q in quarantined), ZERO),
        "certifiable": not quarantined,
    }


def end_of_day_stock(opening, movements, product_id, store_id, day, tz_name: str) -> int:
    """Opening + movements up to the end of the LOCAL day; replaying a movement changes nothing."""
    qty = sum(o["opening_qty"] for o in opening
              if o["product_id"] == product_id and o["store_id"] == store_id)
    unique = {(m["movement_id"], m["source_version"]): m for m in movements}
    tz = ZoneInfo(tz_name)
    for m in unique.values():
        if (m["product_id"] == product_id and m["store_id"] == store_id
                and m["movement_ts"].astimezone(tz).date() <= day):
            qty += m["qty_signed"]
    return qty


def budget_attainment(ca, budgets, month, country, channel, family_id):
    """CA / budget taken at the budget grain; None when the budget is absent or zero."""
    total = sum((b["budget_ca_eur"] for b in budgets
                 if (b["budget_month"], b["country"], b["channel"], b["family_id"])
                 == (month, country, channel, family_id)), Decimal("0"))
    return None if total <= 0 else ca / total