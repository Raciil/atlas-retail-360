from datetime import date

from generator import customers as cu
from generator.contracts import check_record


def test_customers_are_deterministic():
    a = cu.build_customers(42, 100)
    assert a == cu.build_customers(42, 100)
    assert a != cu.build_customers(43, 100)


def test_counts_and_unique_ids():
    crm, events = cu.build_customers(42, 200)
    assert len(crm) == 200
    assert len({c["customer_id"] for c in crm}) == 200
    assert len({e["event_id"] for e in events}) == len(events)
    assert len(events) >= 200  # at least the first event per customer


def test_rows_match_contracts():
    crm, events = cu.build_customers(42, 50)
    for row in crm:
        assert check_record("crm_customers", row) == []
    for row in events:
        assert check_record("customer_segment_events", row) == []


def test_crm_segment_is_last_event_and_first_is_standard():
    crm, events = cu.build_customers(42, 200)
    by_customer: dict[str, list[dict]] = {}
    for e in events:
        by_customer.setdefault(e["customer_id"], []).append(e)
    for c in crm:
        evs = sorted(by_customer[c["customer_id"]], key=lambda e: e["source_version"])
        assert evs[0]["segment"] == "STANDARD"
        assert evs[0]["effective_from"] == c["signup_date"]
        assert evs[-1]["segment"] == c["segment"]
        dates = [e["effective_from"] for e in evs]
        assert dates == sorted(dates) and len(set(dates)) == len(dates)
        assert all(e["recorded_at"].date() >= e["effective_from"] for e in evs)


def test_segment_at_follows_events():
    crm, events = cu.build_customers(42, 300)
    changed = next(
        c for c in crm
        if sum(1 for e in events if e["customer_id"] == c["customer_id"]) >= 2
    )
    evs = sorted(
        (e for e in events if e["customer_id"] == changed["customer_id"]),
        key=lambda e: e["source_version"],
    )
    assert cu.segment_at(events, changed["customer_id"], date(2000, 1, 1)) is None
    assert cu.segment_at(events, changed["customer_id"], evs[0]["effective_from"]) == "STANDARD"
    assert cu.segment_at(events, changed["customer_id"], date(2026, 8, 31)) == changed["segment"]