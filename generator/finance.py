"""Finance: FX rates, budgets, campaign spend (clean dataset, in memory).

Deterministic: same seed -> same output. EUR has no FX row (EUR = 1).
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from generator.config import COUNTRY_CURRENCY, FAMILIES, PERIOD_END, PERIOD_START

FX_START = date(2024, 8, 1)  # a month before the period: allows the 7-day lookback
FX_BASE = {"CHF": 1.05, "TND": 0.30}  # EUR per unit

COUNTRIES = ("FR", "CH", "TN")
BUDGET_VERSION = "V1"

# Monthly budget base (EUR) at 30,000 orders, per country x channel. Web exists in FR only.
CA_BASE = {("FR", "STORE"): 90_000, ("FR", "WEB"): 80_000, ("CH", "STORE"): 40_000, ("TN", "STORE"): 30_000}
FAMILY_SHARE = {"F1": 0.30, "F2": 0.15, "F3": 0.20, "F4": 0.12, "F5": 0.13, "F6": 0.10}
assert set(FAMILY_SHARE) == {f[0] for f in FAMILIES}

N_CAMPAIGNS = 20  # sales.py uses CMP01..CMP20

_CENT = Decimal("0.01")


def _q(v: float | Decimal) -> Decimal:
    return Decimal(str(v)).quantize(_CENT, rounding=ROUND_HALF_UP)


def _utc(d: date, hour: int = 0) -> datetime:
    return datetime.combine(d, time(hour, 0), tzinfo=timezone.utc)


def build_fx_rates(seed: int) -> list[dict]:
    rng = random.Random(f"{seed}:fx")
    rows: list[dict] = []
    for cur in sorted(FX_BASE):
        base = FX_BASE[cur]
        rate = base
        day = FX_START
        while day <= PERIOD_END:
            rate = min(max(rate * (1 + rng.gauss(0, 0.002)), base * 0.92), base * 1.08)
            rows.append(
                {
                    "currency": cur,
                    "rate_date": day,
                    "eur_per_unit": Decimal(str(round(rate, 4))),
                    "updated_at": _utc(day),
                }
            )
            day += timedelta(days=1)
    return rows


def _months() -> list[tuple[int, int]]:
    out, y, m = [], PERIOD_START.year, PERIOD_START.month
    while (y, m) <= (PERIOD_END.year, PERIOD_END.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def build_budgets(seed: int, n_orders: int = 30_000) -> list[dict]:
    rng = random.Random(f"{seed}:budgets")
    scale = (n_orders or 30_000) / 30_000
    rows: list[dict] = []
    for i, (y, m) in enumerate(_months()):
        season = 1.3 if m in (11, 12) else 1.0
        approved = _utc(date(y, m, 1) - timedelta(days=15), 10)
        for (country, channel), base in CA_BASE.items():
            for fam, share in FAMILY_SHARE.items():
                ca = base * scale * share * (1 + 0.008 * i) * season * rng.uniform(0.95, 1.05)
                margin = ca * rng.uniform(0.25, 0.40)
                rows.append(
                    {
                        "budget_month": f"{y:04d}-{m:02d}",
                        "country": country,
                        "channel": channel,
                        "family_id": fam,
                        "version": BUDGET_VERSION,
                        "budget_ca_eur": _q(ca),
                        "budget_margin_eur": _q(margin),
                        "approved_at": approved,
                    }
                )
    return rows


def build_campaign_spend(seed: int) -> list[dict]:
    rng = random.Random(f"{seed}:campaigns")
    n_days = (PERIOD_END - PERIOD_START).days
    rows: list[dict] = []
    for k in range(1, N_CAMPAIGNS + 1):
        cid = f"CMP{k:02d}"
        countries = rng.sample(COUNTRIES, rng.choice([1, 1, 2]))
        channel = rng.choice(["WEB", "STORE"])
        start = PERIOD_START + timedelta(days=rng.randint(0, n_days - 20))
        end = min(start + timedelta(days=rng.randint(20, 90) - 1), PERIOD_END)
        daily = rng.randint(20, 200)
        for country in sorted(countries):
            day = start
            while day <= end:
                rows.append(
                    {
                        "campaign_id": cid,
                        "spend_date": day,
                        "country": country,
                        "channel": channel,
                        "spend": _q(daily * rng.uniform(0.7, 1.3)),
                        "currency": COUNTRY_CURRENCY[country],
                        "updated_at": _utc(day + timedelta(days=1), 6),
                    }
                )
                day += timedelta(days=1)
    rows.sort(key=lambda r: (r["campaign_id"], r["spend_date"], r["country"]))
    return rows