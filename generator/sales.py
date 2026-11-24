"""Sales: orders, order lines, returns (clean dataset, version 1 of everything).

Deterministic: same inputs -> same output. Stores only sell while open, customers
only buy after signup, lines only use products the store stocks (active pairs).
"""
from __future__ import annotations

import random
from bisect import bisect_right
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from generator.config import COUNTRY_CURRENCY, PERIOD_END, PERIOD_START, STORES, WEB_STORE_ID
from generator.refdata import _APPROX_EUR_PER_UNIT, build_stores, store_is_open

_CENT = Decimal("0.01")
ORDER_STATUS_MIX = (("SHIPPED", 88), ("CANCELLED", 4), ("CONFIRMED", 4), ("PENDING", 4))


def _q(v: Decimal) -> Decimal:
    return v.quantize(_CENT, rounding=ROUND_HALF_UP)


def _floor2(v: Decimal) -> Decimal:
    return v.quantize(_CENT, rounding=ROUND_DOWN)


def _pct(rng: random.Random, lo: float, hi: float) -> Decimal:
    return Decimal(str(round(rng.uniform(lo, hi), 4)))


def build_active_pairs(seed: int, products: list[dict], n_pairs: int) -> dict[str, list[str]]:
    """Which products each store stocks and sells: {store_id: [product_id, ...]}."""
    store_ids = [s[0] for s in STORES]
    if n_pairs < len(store_ids):
        raise ValueError(
            f"n_pairs={n_pairs} is below {len(store_ids)} stores: "
            "at least one active product per store is required"
        )
    if not products:
        raise ValueError("products is empty: cannot build active pairs")
    rng = random.Random(f"{seed}:pairs")
    per_store = min(len(products), n_pairs // len(store_ids))
    ids = [p["product_id"] for p in products]
    return {sid: sorted(rng.sample(ids, per_store)) for sid in store_ids}

def line_base(line: dict) -> Decimal:
    """Invoiced amount of a line before the order-level discount."""
    return line["qty_invoiced"] * line["unit_price_ht"] - line["line_discount_ht"]


def allocate_order_discount(order_discount: Decimal, bases: list[tuple[str, Decimal]]) -> dict[str, Decimal]:
    """Spread the order discount over lines, pro rata to positive bases.

    Round each share to 2 decimals; the leftover cents go to the line with the
    highest base, then the smallest line_id (plain string comparison).
    """
    eligible = [(lid, b) for lid, b in bases if b > 0]
    result = {lid: Decimal("0.00") for lid, _ in bases}
    if order_discount == 0 or not eligible:
        return result
    total = sum(b for _, b in eligible)
    for lid, b in eligible:
        result[lid] = _q(order_discount * b / total)
    leftover = order_discount - sum(result.values())
    target = sorted(eligible, key=lambda x: (-x[1], x[0]))[0][0]
    result[target] += leftover
    return result


def order_allocations(order: dict, order_lines: list[dict]) -> dict[str, Decimal]:
    return allocate_order_discount(
        order["order_discount"], [(ln["line_id"], line_base(ln)) for ln in order_lines]
    )


def build_sales(
    seed: int,
    n_orders: int,
    customers: list[dict],
    products: list[dict],
    active_pairs: dict[str, list[str]],
) -> tuple[list[dict], list[dict], list[dict]]:
    """Return (orders, order_lines, returns), all at source_version 1."""
    if n_orders == 0:
        return [], [], []

    rng = random.Random(f"{seed}:sales")
    stores = build_stores()
    price_eur = {p["product_id"]: p["base_price_eur"] for p in products}

    by_country: dict[str, list[dict]] = {}
    for c in sorted(customers, key=lambda c: (c["signup_date"], c["customer_id"])):
        by_country.setdefault(c["country"], []).append(c)
    signups = {k: [c["signup_date"] for c in v] for k, v in by_country.items()}

    n_days = (PERIOD_END - PERIOD_START).days
    days = sorted(PERIOD_START + timedelta(days=rng.randint(0, n_days)) for _ in range(n_orders))
    statuses = [s for s, _ in ORDER_STATUS_MIX]
    status_weights = [w for _, w in ORDER_STATUS_MIX]

    orders: list[dict] = []
    lines: list[dict] = []
    returns: list[dict] = []
    return_n = 0

    for n, day in enumerate(days, start=1):
        order_id = f"O{n:06d}"
        open_stores = [s for s in stores if store_is_open(s, day)]
        store = rng.choices(
            open_stores, weights=[3 if s["store_id"] == WEB_STORE_ID else 1 for s in open_stores]
        )[0]
        tz = ZoneInfo(store["timezone"])
        currency = COUNTRY_CURRENCY[store["country"]]
        rate = _APPROX_EUR_PER_UNIT[currency]
        last_invoice_day = min(PERIOD_END, store["closing_date"] or PERIOD_END)

        order_local = datetime.combine(
            day, time(rng.randint(9, 20), rng.randint(0, 59), rng.randint(0, 59)), tzinfo=tz
        )
        order_utc = order_local.astimezone(timezone.utc)

        customer_id = None
        if rng.random() >= 0.25:  # 25% anonymous
            k = bisect_right(signups.get(store["country"], []), day)
            if k > 0:
                customer_id = by_country[store["country"]][rng.randrange(k)]["customer_id"]

        status = rng.choices(statuses, weights=status_weights)[0]
        campaign_id = f"CMP{rng.randint(1, 20):02d}" if rng.random() < 0.15 else None

        pool = active_pairs[store["store_id"]]
        n_lines = rng.choices([1, 2, 3, 4], weights=[35, 32, 20, 13])[0]
        order_lines: list[dict] = []
        for j, pid in enumerate(rng.sample(pool, min(n_lines, len(pool))), start=1):
            qty_ordered = rng.choices([1, 2, 3, 4], weights=[60, 25, 10, 5])[0]
            price = max(_CENT, _q(price_eur[pid] * _pct(rng, 0.97, 1.03) / rate))
            cancelled = status == "CANCELLED" or (status == "SHIPPED" and rng.random() < 0.03)
            invoiced = status == "SHIPPED" and not cancelled

            qty_invoiced, discount, invoice_ts, updated_at = 0, Decimal("0.00"), None, order_utc
            if invoiced:
                qty_invoiced = qty_ordered
                if qty_ordered >= 2 and rng.random() < 0.10:  # partial invoice
                    qty_invoiced = rng.randint(1, qty_ordered - 1)
                gross = qty_invoiced * price
                if rng.random() < 0.25:
                    discount = _q(gross * _pct(rng, 0.05, 0.20))
                invoice_day = min(day + timedelta(days=rng.randint(0, 2)), last_invoice_day)
                if invoice_day == day:
                    invoice_ts = datetime.combine(day, order_local.time()) + timedelta(minutes=1)
                else:
                    invoice_ts = datetime.combine(
                        invoice_day, time(rng.randint(9, 20), rng.randint(0, 59), rng.randint(0, 59))
                    )
                updated_at = invoice_ts.replace(tzinfo=tz).astimezone(timezone.utc)

            order_lines.append(
                {
                    "order_id": order_id,
                    "line_id": f"L{j}",
                    "source_version": 1,
                    "product_id": pid,
                    "qty_ordered": qty_ordered,
                    "qty_invoiced": qty_invoiced,
                    "unit_price_ht": price,
                    "line_discount_ht": discount,
                    "invoice_ts": invoice_ts,  # local store time, no offset
                    "is_cancelled": cancelled,
                    "updated_at": updated_at,
                }
            )

        total_base = sum((line_base(ln) for ln in order_lines if line_base(ln) > 0), Decimal("0"))
        order_discount = Decimal("0.00")
        if total_base > 0 and rng.random() < 0.20:
            order_discount = _q(total_base * _pct(rng, 0.01, 0.05))

        order = {
            "order_id": order_id,
            "source_version": 1,
            "customer_id": customer_id,
            "store_id": store["store_id"],
            "channel": "WEB" if store["store_id"] == WEB_STORE_ID else "STORE",
            "order_ts": order_local,  # aware, store timezone
            "status": status,
            "currency": currency,
            "campaign_id": campaign_id,
            "order_discount": order_discount,
            "updated_at": order_utc,
        }
        orders.append(order)
        lines.extend(order_lines)

        # Returns: at most one per invoiced line, never above what was invoiced or paid.
        alloc = order_allocations(order, order_lines)
        for ln in order_lines:
            if ln["qty_invoiced"] == 0 or rng.random() >= 0.08:
                continue
            invoice_day = ln["invoice_ts"].date()
            return_day = invoice_day + timedelta(days=rng.randint(1, 30))
            if return_day > last_invoice_day:
                continue
            qty_ret = rng.randint(1, ln["qty_invoiced"])
            net = line_base(ln) - alloc[ln["line_id"]]
            refund = _floor2(net * qty_ret / ln["qty_invoiced"])
            if refund <= 0:
                continue
            return_n += 1
            return_local = datetime.combine(
                return_day, time(rng.randint(9, 20), rng.randint(0, 59), rng.randint(0, 59)), tzinfo=tz
            )
            returns.append(
                {
                    "return_id": f"R{return_n:06d}",
                    "source_version": 1,
                    "order_id": order_id,
                    "line_id": ln["line_id"],
                    "return_ts": return_local,
                    "qty_returned": qty_ret,
                    "refund_ht": refund,
                    "restocked": rng.random() < 0.80,
                    "status": rng.choices(["ACCEPTED", "PENDING", "REJECTED"], weights=[85, 8, 7])[0],
                    "updated_at": return_local.astimezone(timezone.utc),
                }
            )

    return orders, lines, returns