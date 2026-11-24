"""Reference data: stores, product catalog with business versions, calendar.

Stores, families, period and timezones come from generator/config.py.
Deterministic: same (seed, n_products) -> same output.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from generator.config import (
    COUNTRY_TIMEZONE,
    FAMILIES,
    PERIOD_END,  # noqa: F401
    PERIOD_START,  # noqa: F401
    STORES,
    WEB_STORE_ID,
)

TIMEZONES = COUNTRY_TIMEZONE
CALENDAR_START = date(2024, 1, 1)
CALENDAR_END = date(2026, 12, 31)
CATALOG_START = date(2024, 1, 1)

# (price_low_eur, price_high_eur, cost_ratio_low, cost_ratio_high)
FAMILY_PARAMS = {
    "F1": (20, 900, "0.70", "0.85"),  # Electronique
    "F2": (15, 120, "0.50", "0.65"),  # Maison
    "F3": (10, 150, "0.35", "0.55"),  # Mode
    "F4": (10, 250, "0.50", "0.65"),  # Sport
    "F5": (5, 90, "0.30", "0.50"),    # Beaute
    "F6": (3, 40, "0.60", "0.75"),    # Alimentaire
}
assert set(FAMILY_PARAMS) == {f[0] for f in FAMILIES}

# Only used to build plausible costs. Real conversions use fx_rates.
_APPROX_EUR_PER_UNIT = {"EUR": Decimal("1"), "CHF": Decimal("1.05"), "TND": Decimal("0.30")}
_CENT = Decimal("0.01")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _utc_midnight(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def build_stores() -> list[dict]:
    return [
        {
            "store_id": sid,
            "country": country,
            "timezone": TIMEZONES[country],
            "opening_date": opening,
            "closing_date": closing,
            "label": label,
        }
        for sid, country, label, opening, closing in STORES
    ]


def store_is_open(store: dict, day: date) -> bool:
    if day < store["opening_date"]:
        return False
    return store["closing_date"] is None or day <= store["closing_date"]


def build_calendar(start: date = CALENDAR_START, end: date = CALENDAR_END) -> list[dict]:
    rows: list[dict] = []
    day = start
    while day <= end:
        comparable = day - timedelta(days=364)  # same weekday, previous year
        rows.append(
            {
                "calendar_date": day,
                "month": day.month,
                "quarter": (day.month - 1) // 3 + 1,
                "year": day.year,
                "comparable_day": comparable if comparable >= start else None,
                "year_month": f"{day.year:04d}-{day.month:02d}",
                "day_of_week": day.isoweekday(),
                "is_weekend": day.isoweekday() >= 6,
            }
        )
        day += timedelta(days=1)
    return rows


def build_catalog(seed: int, n_products: int = 1000) -> tuple[list[dict], list[dict]]:
    """Return (products, product_versions).

    product_versions follow the contract: intervals [from, to[, no gap,
    no overlap, exactly one open version per product.
    """
    rng = random.Random(f"{seed}:catalog")
    first_change_day = date(2024, 10, 1)
    span_days = (date(2026, 6, 30) - first_change_day).days
    family_ids = [f[0] for f in FAMILIES]
    family_labels = dict(FAMILIES)

    products: list[dict] = []
    versions: list[dict] = []

    for i in range(1, n_products + 1):
        product_id = f"P{i:04d}"
        fam_id = family_ids[(i - 1) % len(family_ids)]
        p_lo, p_hi, r_lo, r_hi = FAMILY_PARAMS[fam_id]
        base_price = _q(Decimal(str(round(rng.uniform(p_lo, p_hi), 2))))
        ratio = Decimal(str(round(rng.uniform(float(r_lo), float(r_hi)), 4)))
        cost_currency = rng.choices(["EUR", "CHF", "TND"], weights=[80, 10, 10])[0]
        eur_per_unit = _APPROX_EUR_PER_UNIT[cost_currency]
        label = f"{family_labels[fam_id]} article {i:04d}"

        products.append(
            {
                "product_id": product_id,
                "family_id": fam_id,
                "label": label,
                "base_price_eur": base_price,
                "cost_currency": cost_currency,
            }
        )

        n_changes = rng.choice([0, 0, 1, 1, 2, 3])
        offsets = sorted(rng.sample(range(span_days + 1), n_changes))
        change_days = [first_change_day + timedelta(days=o) for o in offsets]

        starts = [CATALOG_START] + change_days
        eur_cost = base_price * ratio
        current_family = fam_id
        for idx, start in enumerate(starts):
            if idx > 0:
                eur_cost = eur_cost * Decimal(str(round(rng.uniform(0.90, 1.15), 4)))
                if rng.random() < 0.03:  # rare family reclassification
                    others = [f for f in family_ids if f != current_family]
                    current_family = rng.choice(others)
            end = starts[idx + 1] if idx + 1 < len(starts) else None
            versions.append(
                {
                    "product_id": product_id,
                    "effective_from": start,
                    "family_id": current_family,
                    "label": label,
                    "unit_cost": _q(eur_cost / eur_per_unit),
                    "cost_currency": cost_currency,
                    "effective_to": end,
                    "updated_at": _utc_midnight(start),
                }
            )

    return products, versions


def version_at(versions: list[dict], product_id: str, day: date) -> dict | None:
    """The single version valid on `day` ([from, to[ semantics), or None.

    For the generator and independent oracles only, never for dbt.
    """
    found = [
        v for v in versions
        if v["product_id"] == product_id
        and v["effective_from"] <= day
        and (v["effective_to"] is None or day < v["effective_to"])
    ]
    assert len(found) <= 1, f"overlapping versions for {product_id} at {day}"
    return found[0] if found else None