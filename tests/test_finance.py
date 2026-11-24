from datetime import timedelta

from generator import finance as fi
from generator.config import PERIOD_END, PERIOD_START
from generator.contracts import check_record


def test_finance_is_deterministic():
    assert fi.build_fx_rates(42) == fi.build_fx_rates(42)
    assert fi.build_budgets(42) == fi.build_budgets(42)
    assert fi.build_campaign_spend(42) == fi.build_campaign_spend(42)
    assert fi.build_fx_rates(42) != fi.build_fx_rates(43)


def test_rows_match_contracts():
    for row in fi.build_fx_rates(42):
        assert check_record("fx_rates", row) == []
    for row in fi.build_budgets(42):
        assert check_record("budgets", row) == []
    for row in fi.build_campaign_spend(42):
        assert check_record("campaign_spend", row) == []


def test_fx_has_no_eur_no_gap_no_duplicate():
    rows = fi.build_fx_rates(42)
    assert {r["currency"] for r in rows} == {"CHF", "TND"}
    assert len({(r["currency"], r["rate_date"]) for r in rows}) == len(rows)
    days = (PERIOD_END - fi.FX_START).days + 1
    assert len(rows) == 2 * days
    assert fi.FX_START <= PERIOD_START - timedelta(days=7)
    assert all(r["eur_per_unit"] > 0 for r in rows)


def test_fx_rates_stay_realistic():
    for r in fi.build_fx_rates(42):
        base = fi.FX_BASE[r["currency"]]
        assert base * 0.91 <= float(r["eur_per_unit"]) <= base * 1.09


def test_budget_grain_and_size():
    rows = fi.build_budgets(42)
    keys = {(r["budget_month"], r["country"], r["channel"], r["family_id"], r["version"]) for r in rows}
    assert len(keys) == len(rows) == 24 * 4 * 6
    assert {r["channel"] for r in rows if r["country"] != "FR"} == {"STORE"}
    assert all(0 < r["budget_margin_eur"] < r["budget_ca_eur"] for r in rows)


def test_budget_scales_with_volume():
    small = sum(r["budget_ca_eur"] for r in fi.build_budgets(42, 3_000))
    big = sum(r["budget_ca_eur"] for r in fi.build_budgets(42, 30_000))
    assert 9 < big / small < 11


def test_campaign_spend_rules():
    rows = fi.build_campaign_spend(42)
    assert len({(r["campaign_id"], r["spend_date"], r["country"]) for r in rows}) == len(rows)
    assert len({r["campaign_id"] for r in rows}) == fi.N_CAMPAIGNS
    assert all(r["spend"] > 0 for r in rows)
    assert all(PERIOD_START <= r["spend_date"] <= PERIOD_END for r in rows)
    expected = {"FR": "EUR", "CH": "CHF", "TN": "TND"}
    assert all(r["currency"] == expected[r["country"]] for r in rows)