import csv
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pyarrow.parquet as pq
import pytest

from generator import cli
from generator.config import Profile
from generator.contracts import CONTRACTS, column_names
from generator.writers import to_text, write_source

SPEC = Profile("TEST", 200, 100, 60, 0, 120)


@pytest.fixture(scope="module")
def data():
    return cli.build_all(42, SPEC)


def test_to_text_rules():
    assert to_text(Decimal("12.30")) == "12.30"
    assert to_text(True) == "true" and to_text(False) == "false"
    assert to_text(None) is None
    assert to_text(date(2025, 1, 10)) == "2025-01-10"
    assert to_text(datetime(2025, 1, 10, 9, 30)) == "2025-01-10T09:30:00"
    assert to_text(datetime(2025, 1, 10, 9, 30, tzinfo=timezone.utc)) == "2025-01-10T09:30:00Z"
    tunis = datetime(2025, 1, 10, 9, 30, tzinfo=ZoneInfo("Africa/Tunis"))
    assert to_text(tunis) == "2025-01-10T09:30:00+01:00"


def test_csv_follows_contract(tmp_path, data):
    info = write_source("stores", data["stores"], tmp_path)
    with open(info["path"], encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        assert reader.fieldnames == column_names("stores")
    assert len(rows) == 12
    assert rows[0]["closing_date"] == ""
    assert rows[7]["closing_date"] == "2026-03-31"


def test_csv_booleans_and_local_invoice_time(tmp_path, data):
    info = write_source("order_lines", data["order_lines"], tmp_path)
    with open(info["path"], encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert {r["is_cancelled"] for r in rows} <= {"true", "false"}
    invoiced = [r["invoice_ts"] for r in rows if r["invoice_ts"]]
    assert invoiced and all(len(t) == 19 for t in invoiced)  # no offset
    assert all(r["updated_at"].endswith("Z") for r in rows)


def test_jsonl_follows_contract(tmp_path, data):
    info = write_source("orders", data["orders"], tmp_path)
    with open(info["path"], encoding="utf-8") as f:
        lines = f.read().splitlines()
    assert len(lines) == len(data["orders"])
    rec = json.loads(lines[0])
    assert list(rec) == column_names("orders")
    assert rec["updated_at"].endswith("Z")
    assert rec["order_ts"][-6] in "+-"  # explicit offset
    assert isinstance(rec["order_discount"], str)
    assert isinstance(rec["source_version"], int)


def test_parquet_roundtrip(tmp_path, data):
    info = write_source("product_versions", data["product_versions"], tmp_path)
    back = pq.read_table(info["path"]).to_pylist()
    assert back == data["product_versions"]


def test_all_14_sources_are_written(tmp_path, data):
    results = cli.write_all(data, tmp_path)
    assert {r["source"] for r in results} == set(CONTRACTS)
    for r in results:
        assert r["rows"] == len(data[r["source"]])
        assert len(r["checksum"]) == 64


def test_same_data_gives_same_files(tmp_path, data):
    a = write_source("orders", data["orders"], tmp_path / "a")
    b = write_source("orders", cli.build_all(42, SPEC)["orders"], tmp_path / "b")
    assert a["checksum"] == b["checksum"]