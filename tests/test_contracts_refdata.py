from datetime import date

import pyarrow as pa

from generator import config, refdata
from generator.contracts import (
    CHANNELS,
    CONTRACTS,
    SEGMENTS,
    cdc_envelope_columns,
    check_record,
    column_names,
    get_contract,
    pyarrow_schema,
)


def test_contracts_are_well_formed():
    assert len(CONTRACTS) == 14
    for name, contract in CONTRACTS.items():
        names = column_names(name)
        assert len(names) == len(set(names)), f"duplicate column in {name}"
        assert set(contract.key) <= set(names), f"key not in columns for {name}"
        assert contract.fmt in {"csv", "jsonl", "parquet"}


def test_cdc_envelope_does_not_duplicate_source_version():
    assert "source_version" not in cdc_envelope_columns("orders")
    assert "op" in cdc_envelope_columns("orders")
    assert "entity_key" in cdc_envelope_columns("returns")


def test_check_record_flags_missing_and_null():
    assert check_record("stores", {"store_id": "S01"})
    full = {c: "x" for c in column_names("stores")}
    full["closing_date"] = None
    assert check_record("stores", full) == []
    full["country"] = None
    assert check_record("stores", full) == ["null:country"]


def test_pyarrow_schema_for_parquet_sources():
    schema = pyarrow_schema("product_versions")
    assert schema.field("effective_from").type == pa.date32()
    assert schema.field("unit_cost").type == pa.decimal128(18, 4)
    assert schema.field("effective_to").nullable is True
    assert get_contract("stock_counts").fmt == "parquet"


def test_stores_reference():
    stores = refdata.build_stores()
    assert len(stores) == 12
    by_country = {}
    for s in stores:
        by_country.setdefault(s["country"], []).append(s["store_id"])
    assert {k: len(v) for k, v in by_country.items()} == {"FR": 5, "CH": 3, "TN": 4}
    assert all(s["timezone"] == refdata.TIMEZONES[s["country"]] for s in stores)
    by_id = {s["store_id"]: s for s in stores}
    assert refdata.store_is_open(by_id["S04"], date(2024, 11, 14)) is False
    assert refdata.store_is_open(by_id["S04"], date(2024, 11, 15)) is True
    assert refdata.store_is_open(by_id["S08"], date(2026, 3, 31)) is True
    assert refdata.store_is_open(by_id["S08"], date(2026, 4, 1)) is False


def test_calendar_is_contiguous_with_comparable_day():
    cal = refdata.build_calendar()
    assert len(cal) == 1096
    assert cal[0]["comparable_day"] is None
    row = next(r for r in cal if r["calendar_date"] == date(2026, 1, 15))
    assert row["comparable_day"] == date(2025, 1, 16)
    assert row["comparable_day"].isoweekday() == row["day_of_week"]
    assert set(column_names("calendar")) <= set(row)


def test_catalog_is_deterministic():
    a = refdata.build_catalog(42, 50)
    assert a == refdata.build_catalog(42, 50)
    assert a != refdata.build_catalog(43, 50)


def test_product_versions_have_no_gap_no_overlap_one_open():
    _, versions = refdata.build_catalog(42, 200)
    by_product: dict[str, list[dict]] = {}
    for v in versions:
        by_product.setdefault(v["product_id"], []).append(v)
    for pid, vs in by_product.items():
        vs.sort(key=lambda v: v["effective_from"])
        assert vs[0]["effective_from"] == refdata.CATALOG_START
        assert vs[-1]["effective_to"] is None
        assert sum(1 for v in vs if v["effective_to"] is None) == 1
        for cur, nxt in zip(vs, vs[1:]):
            assert cur["effective_to"] == nxt["effective_from"], pid
    assert refdata.version_at(versions, "P0001", date(2026, 1, 15)) is not None


def test_product_version_rows_match_contract():
    _, versions = refdata.build_catalog(42, 20)
    for row in versions:
        assert check_record("product_versions", row) == []


def test_contracts_and_refdata_share_config():
    assert SEGMENTS == config.SEGMENTS
    assert CHANNELS == config.CHANNELS
    assert refdata.WEB_STORE_ID == config.WEB_STORE_ID == "S05"
    _, versions = refdata.build_catalog(42, 60)
    assert {v["family_id"] for v in versions} <= {f[0] for f in config.FAMILIES}