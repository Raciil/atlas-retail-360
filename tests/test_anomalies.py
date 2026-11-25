import csv
import json
from collections import Counter
from datetime import date

import pytest

from generator import cli
from generator import stock as st
from generator.anomalies import ANOMALY_TYPES, REGISTRY, SEVERITIES, inject, write_perturbed
from generator.config import Profile
from generator.contracts import CONTRACTS
from generator.manifest import build_manifest, load_manifest, verify_manifest, write_manifest

SPEC = Profile("TEST", 600, 200, 60, 0, 120)
EXPECTED_TYPES = {
    "exact_duplicate", "conflicting_duplicate", "null_key", "invalid_date", "malformed_amount",
    "missing_reference", "unknown_currency", "missing_fx_rate", "late_event", "out_of_order",
    "deletion", "reactivation", "schema_change", "excessive_return", "negative_stock",
}


@pytest.fixture(scope="module")
def world():
    clean = cli.build_all(42, SPEC)
    sizes = {k: len(v) for k, v in clean.items()}
    perturbed, log = inject(clean, 42)
    return clean, sizes, perturbed, log


def _rows(perturbed, key):
    return [ln for ln in perturbed["order_lines"]
            if (ln["order_id"], ln["line_id"]) == (key["order_id"], key["line_id"])]


def test_registry_has_15_unique_types():
    assert len(ANOMALY_TYPES) == 15
    assert {t[1] for t in ANOMALY_TYPES} == EXPECTED_TYPES
    assert len({t[0] for t in ANOMALY_TYPES}) == 15
    assert all(meta["severity"] in SEVERITIES for meta in REGISTRY.values())


def test_each_type_is_injected_exactly_once(world):
    *_, log = world
    assert sorted(e["type"] for e in log) == sorted(EXPECTED_TYPES)
    assert [e["anomaly_id"] for e in log] == [f"A{n:02d}" for n in range(1, 16)]
    for e in log:
        assert set(e) == {"anomaly_id", "type", "source", "severity", "key", "injected"}
        assert e["severity"] in SEVERITIES


def test_clean_dataset_is_untouched(world):
    clean, sizes, *_ = world
    assert {k: len(v) for k, v in clean.items()} == sizes


def test_injection_is_deterministic(world):
    clean, _, perturbed, log = world
    again, log2 = inject(clean, 42)
    assert log == log2
    assert again["orders"] == perturbed["orders"]
    assert again["order_lines"] == perturbed["order_lines"]


def test_exact_and_conflicting_duplicates(world):
    *_, perturbed, log = world
    entry = {e["type"]: e for e in log}
    counts = Counter((o["order_id"], o["source_version"]) for o in perturbed["orders"])
    assert sum(1 for n in counts.values() if n > 1) == 2
    k = entry["exact_duplicate"]["key"]
    same = [o for o in perturbed["orders"] if (o["order_id"], o["source_version"]) == (k["order_id"], k["source_version"])]
    assert len(same) == 2 and same[0] == same[1]
    k = entry["conflicting_duplicate"]["key"]
    diff = [o for o in perturbed["orders"] if (o["order_id"], o["source_version"]) == (k["order_id"], k["source_version"])]
    assert len(diff) == 2 and diff[0] != diff[1]


def test_bad_values_are_injected(world):
    *_, perturbed, _ = world
    bad = {ln["line_id"]: ln for ln in perturbed["order_lines"] if ln["line_id"] in ("L91", "L92", "L93", "L94")}
    assert set(bad) == {"L91", "L92", "L93", "L94"}
    assert bad["L94"]["order_id"] is None
    assert bad["L91"]["invoice_ts"] == "2026-02-30T10:15:00"
    assert bad["L92"]["unit_price_ht"] == "12,5O"
    assert bad["L93"]["product_id"] == "P9999"
    assert any(o["currency"] == "USD" for o in perturbed["orders"])


def test_fx_window_removed(world):
    clean, _, perturbed, log = world
    entry = next(e for e in log if e["type"] == "missing_fx_rate")
    assert len(clean["fx_rates"]) - len(perturbed["fx_rates"]) == 12 == entry["key"]["rows_removed"]
    gone = [r for r in perturbed["fx_rates"]
            if r["currency"] == "CHF" and date(2026, 1, 2) <= r["rate_date"] <= date(2026, 1, 13)]
    assert gone == []
    assert any(r["currency"] == "TND" and r["rate_date"] == date(2026, 1, 5) for r in perturbed["fx_rates"])


def test_cdc_style_anomalies(world):
    *_, perturbed, log = world
    entry = {e["type"]: e for e in log}
    late = _rows(perturbed, entry["late_event"]["key"])
    assert [r["source_version"] for r in late] == [1, 2]
    assert late[1]["updated_at"].month == 9 and late[1]["updated_at"] > late[0]["updated_at"]
    ooo = _rows(perturbed, entry["out_of_order"]["key"])
    assert [r["source_version"] for r in ooo] == [1, 3, 2]
    deleted = _rows(perturbed, entry["deletion"]["key"])
    assert [r["source_version"] for r in deleted] == [1, 2] and deleted[1]["op"] == "D"
    back = _rows(perturbed, entry["reactivation"]["key"])
    assert [r["source_version"] for r in back] == [1, 2, 3]
    assert [r.get("op") for r in back] == [None, "D", "I"]


def test_excessive_return_and_negative_stock(world):
    clean, _, perturbed, _ = world
    ret = next(r for r in perturbed["returns"] if r["return_id"] == "R900001")
    line = next(ln for ln in clean["order_lines"]
                if (ln["order_id"], ln["line_id"]) == (ret["order_id"], ret["line_id"]))
    assert ret["qty_returned"] > line["qty_invoiced"]
    mv = next(m for m in perturbed["stock_movements"] if m["movement_id"] == "M9000001")
    assert st.end_of_day_stock(perturbed["opening_stock"], perturbed["stock_movements"],
                               mv["product_id"], mv["store_id"], date(2026, 8, 31)) < 0


def test_schema_change_adds_a_column_to_the_last_rows(world):
    *_, perturbed, _ = world
    n_with = sum(1 for r in perturbed["returns"] if "return_reason" in r)
    assert n_with == min(5, len(perturbed["returns"]))
    assert "return_reason" not in perturbed["returns"][0]


def test_write_perturbed_files_and_manifest(tmp_path, world):
    *_, perturbed, log = world
    results = write_perturbed(perturbed, tmp_path)
    assert {r["source"] for r in results} == set(CONTRACTS)
    manifest = build_manifest(results, 42, "TEST", "perturbed")
    manifest["anomalies"] = log
    write_manifest(manifest, tmp_path)
    assert verify_manifest(tmp_path) == []
    assert len(load_manifest(tmp_path)["anomalies"]) == 15
    with open(tmp_path / "returns" / "returns__B0001_FULL.jsonl", encoding="utf-8") as f:
        recs = [json.loads(line) for line in f]
    assert all("return_reason" in r for r in recs)
    assert sum(1 for r in recs if r["return_reason"] is not None) == 5
    with open(tmp_path / "order_lines" / "order_lines__B0001_FULL.csv", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    assert "op" in reader.fieldnames
    assert sorted(r["op"] for r in rows if r["op"]) == ["D", "D", "I"]


def test_too_small_dataset_raises(world):
    clean, *_ = world
    with pytest.raises(ValueError):
        inject({k: [] for k in clean}, 42)
