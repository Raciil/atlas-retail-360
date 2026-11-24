import json
import random
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest

from generator import micro
from generator import sales as sa
from generator import stock as st
from generator.contracts import check_record
from oracles import reference_calc as ref

EXPECTED = json.loads(
    (Path(__file__).parent.parent / "oracles" / "expected_micro.json").read_text(encoding="utf-8")
)
MONEY_CASES = ["T01", "T02", "T03", "T04", "T06", "T09", "T10"]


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


def test_all_cases_present_and_deterministic():
    cases = micro.build_micro()
    assert list(cases) == [f"T{n:02d}" for n in range(1, 11)]
    assert cases == micro.build_micro()


def test_fixture_rows_match_contracts():
    for cid, case in micro.build_micro().items():
        for source, rows in case.items():
            for row in rows:
                assert check_record(source, row) == [], (cid, source)


@pytest.mark.parametrize("cid", MONEY_CASES)
def test_oracle_matches_hand_computed_values(cid):
    result = ref.evaluate(micro.build_micro()[cid])
    for key, want in EXPECTED[cid].items():
        assert _cmp(result[key]) == _cmp(want), (cid, key)


def test_production_allocation_matches_t01():
    got = sa.allocate_order_discount(Decimal("23"), [("L1", Decimal("180")), ("L2", Decimal("50"))])
    assert _cmp(got) == _cmp(EXPECTED["T01"]["allocations"])


def test_production_allocation_matches_oracle_on_random_inputs():
    rng = random.Random(7)
    checked = 0
    for _ in range(300):
        n = rng.randint(1, 5)
        bases = [(f"L{i}", Decimal(rng.randint(-500, 50000)) / 100) for i in range(1, n + 1)]
        positive = sum((b for _, b in bases if b > 0), Decimal("0"))
        if positive == 0:
            continue
        discount = (positive * Decimal(rng.randint(0, 100)) / 100).quantize(Decimal("0.01"))
        prod = sa.allocate_order_discount(discount, bases)
        assert prod == ref.allocate(discount, dict(bases))
        assert sum(prod.values()) == discount
        checked += 1
    assert checked > 100


def test_t05_stock_oracle_production_and_replay():
    case = micro.build_micro()["T05"]
    exp = EXPECTED["T05"]
    day, before = date(2026, 1, 10), date(2026, 1, 9)
    opening, moves = case["opening_stock"], case["stock_movements"]
    assert ref.end_of_day_stock(opening, moves, "P5", "S01", day, "Europe/Paris") == int(exp["stock_end"])
    assert ref.end_of_day_stock(opening, moves, "P5", "S01", before, "Europe/Paris") == int(exp["stock_day_before"])
    assert st.end_of_day_stock(opening, moves, "P5", "S01", day) == int(exp["stock_end"])
    assert ref.end_of_day_stock(opening, moves * 2, "P5", "S01", day, "Europe/Paris") == int(exp["stock_end"])


def test_t07_cdc_out_of_order_keeps_highest_version():
    case = micro.build_micro()["T07"]
    assert [ln["source_version"] for ln in case["order_lines"]] == [1, 3, 2]
    prices = ref.current_prices(case["order_lines"])
    assert len(prices) == int(EXPECTED["T07"]["business_lines"])
    assert prices[("O7", "L1")] == Decimal(EXPECTED["T07"]["current_price"])


def test_t08_budget_is_compared_at_its_grain():
    case = micro.build_micro()["T08"]
    exp = EXPECTED["T08"]
    ca = ref.evaluate(case)["sales_ca"]
    assert ca == Decimal(exp["sales_ca"])
    assert sum(b["budget_ca_eur"] for b in case["budgets"]) == Decimal(exp["budget_ca"])
    assert ref.budget_attainment(ca, case["budgets"], "2026-01", "FR", "STORE", "F1") == Decimal(exp["attainment"])