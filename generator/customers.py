"""Customers: CRM current state + segment change events.

Deterministic: same (seed, n_customers) -> same output.
The CRM segment is always the segment of the customer's last event.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone

from generator.config import PERIOD_END, SEGMENTS

CUSTOMER_START = date(2023, 1, 1)
COUNTRIES = ["FR", "CH", "TN"]
COUNTRY_WEIGHTS = [55, 20, 25]


def _utc(d: date, hour: int = 8) -> datetime:
    return datetime.combine(d, time(hour, 0), tzinfo=timezone.utc)


def build_customers(seed: int, n_customers: int = 6000) -> tuple[list[dict], list[dict]]:
    """Return (crm_customers rows, customer_segment_events rows)."""
    rng = random.Random(f"{seed}:customers")
    span = (PERIOD_END - timedelta(days=30) - CUSTOMER_START).days

    customers: list[dict] = []
    events: list[dict] = []
    event_n = 0

    for i in range(1, n_customers + 1):
        cid = f"C{i:05d}"
        country = rng.choices(COUNTRIES, weights=COUNTRY_WEIGHTS)[0]
        signup = CUSTOMER_START + timedelta(days=rng.randint(0, span))

        segment = "STANDARD"
        eff = signup
        version = 1
        last_recorded = None

        n_changes = rng.choice([0, 0, 1, 1, 2, 3])
        steps = [(segment, eff)]
        for _ in range(n_changes):
            eff = eff + timedelta(days=rng.randint(20, 240))
            if eff > PERIOD_END:
                break
            segment = rng.choice([s for s in SEGMENTS if s != segment])
            steps.append((segment, eff))

        for seg, eff_from in steps:
            event_n += 1
            last_recorded = _utc(eff_from) + timedelta(days=rng.randint(0, 2))
            events.append(
                {
                    "event_id": f"E{event_n:06d}",
                    "customer_id": cid,
                    "segment": seg,
                    "effective_from": eff_from,
                    "source_version": version,
                    "recorded_at": last_recorded,
                }
            )
            version += 1

        customers.append(
            {
                "customer_id": cid,
                "country": country,
                "segment": steps[-1][0],
                "signup_date": signup,
                "email_synthetic": f"{cid.lower()}@example.test",
                "updated_at": last_recorded,
            }
        )

    return customers, events


def segment_at(events: list[dict], customer_id: str, day: date) -> str | None:
    """Segment valid for a customer on `day` (latest event with effective_from <= day).

    For the generator and independent oracles only, never for dbt.
    """
    valid = [
        e for e in events
        if e["customer_id"] == customer_id and e["effective_from"] <= day
    ]
    if not valid:
        return None
    return max(valid, key=lambda e: (e["effective_from"], e["source_version"]))["segment"]