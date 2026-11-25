import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from generator import customers as cu
from generator import micro_extra as mx
from generator import sales as sa
from generator.contracts import check_record
from oracles import reference_calc as ref
from oracles import reference_extra as rx

EXPECTED = json.loads(
    (Path(__file__).parent.parent / "oracles" / "expected_micro_extra.json").read_text(encoding="utf-8")
)


def _cmp(v):
    """Make expected (JSON strings) and computed values comparable."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, dict):
        return {k: _cmp(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_cmp(x) for x in v]
    if isinstance(v, (int, Decimal)):
        return Decimal(v)
    if isinstance(v, str):
        try:
            return Decimal(v)
        except InvalidOperation:
            return v
    return v


def _check_keys(result, expected):
    for key, want in expected.items():
        assert _cmp(result[key]) == _cmp(want), key


def test_six_cases_present_and_deterministic():
    cases = mx.build_micro_extra()
    assert list(cases) == [f"T{n:02d}" for n in range(11, 17)]
    assert cases == mx.build_micro_extra()


def test_fixture_rows_match_contracts():
    for cid, case in mx.build_micro_extra().items():
        for source, rows in case.items():
            for row in rows:
                assert check_record(source, row) == [], (cid, source)


def test_t11_rounding_leftover_goes_to_smallest_text_line_id():
    case = mx.build_micro_extra()["T11"]
    _check_keys(ref.evaluate(case), EXPECTED["T11"])
    prod = sa.allocate_order_discount(
        Decimal("10"), [("L2", Decimal("100")), ("L10", Decimal("100")), ("L9", Decimal("100"))]
    )
    assert _cmp(prod) == _cmp(EXPECTED["T11"]["allocations"])


def test_t12_segment_history_vs_current_portfolio():
    case = mx.build_micro_extra()["T12"]
    exp = EXPECTED["T12"]
    events = case["customer_segment_events"]
    for day, want in exp["segment_by_day"].items():
        d = date.fromisoformat(day)
        assert rx.segment_at(events, "C12", d) == want
        assert cu.segment_at(events, "C12", d) == want  # production agrees with the oracle
    assert _cmp(rx.sales_by_segment(case, "historical")) == _cmp(exp["ca_historical"])
    assert _cmp(rx.sales_by_segment(case, "current")) == _cmp(exp["ca_current"])
    total = sum(rx.sales_by_segment(case, "historical").values())
    assert total == sum(rx.sales_by_segment(case, "current").values()) == Decimal(exp["total"])


def test_t13_partially_invoiced_order():
    case = mx.build_micro_extra()["T13"]
    _check_keys(ref.evaluate(case), EXPECTED["T13"])
    assert [ln["qty_invoiced"] for ln in case["order_lines"]] == [2, 0]


def test_t14_overlapping_history_blocks_valuation():
    case = mx.build_micro_extra()["T14"]
    assert rx.find_overlaps(case["product_versions"]) == EXPECTED["T14"]["overlaps"]
    result = rx.evaluate_safe(case)
    assert result["blocked"] is EXPECTED["T14"]["blocked"]
    assert "2 versions" in result["reason"]


def test_gap_detection_on_inline_versions():
    def v(frm, to):
        return {"product_id": "PX", "effective_from": frm, "effective_to": to}

    versions = [v(date(2024, 1, 1), date(2026, 1, 10)), v(date(2026, 1, 12), None)]
    assert rx.find_gaps(versions) == [{"product_id": "PX", "from": "2026-01-10", "to": "2026-01-12"}]
    assert rx.find_overlaps(versions) == []


def test_t15_delete_then_reactivate():
    case = mx.build_micro_extra()["T15"]
    exp = EXPECTED["T15"]
    assert [r["source_version"] for r in case["order_lines"]] == [1, 5, 4, 6]  # v4 arrives late
    assert len(case["order_lines"]) == exp["versions_kept"]
    _check_keys(rx.evaluate_cdc(case), exp["final"])
    _check_keys(rx.evaluate_cdc(case, max_version=5), exp["after_delete"])
    _check_keys(rx.evaluate_cdc(case, max_version=4), exp["before_delete"])


def test_t16_closure_v1_vs_v2():
    case = mx.build_micro_extra()["T16"]
    exp = EXPECTED["T16"]
    result = rx.closure_versions(case, mx.CLOSING_DATE)
    _check_keys(result["v1"], exp["v1"])
    _check_keys(result["v2"], exp["v2"])
    assert result["ca_diff"] == Decimal(exp["ca_diff"])