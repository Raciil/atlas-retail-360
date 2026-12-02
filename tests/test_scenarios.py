import csv
import json
from datetime import date

import pyarrow.parquet as pq
import pytest

from generator import cli
from generator.cdc import CDC_SOURCES, current_state, entity_key, make_event
from generator.config import Profile
from generator.contracts import CDC_METADATA, CDC_OPS, column_names
from generator.manifest import load_manifest, verify_manifest
from generator.scenarios import BUILDERS, build_incident, write_incident
from generator.writers import file_checksum

SPEC = Profile("TEST", 600, 200, 60, 0, 120)
IDS = [f"I{n:02d}" for n in range(1, 13)]
ENVELOPE = [c.name for c in CDC_METADATA]


@pytest.fixture(scope="module")
def data():
    return cli.build_all(42, SPEC)


@pytest.fixture(scope="module")
def inc(data):
    return {i: build_incident(i, data, 42) for i in IDS}


def _events(incident, source, batch=None):
    return [e for b in incident.batches if batch in (None, b.batch_id)
            for e in b.sources.get(source, [])]


def test_all_twelve_incidents_exist_and_are_deterministic(data, inc):
    assert list(BUILDERS) == IDS
    for i in IDS:
        again = build_incident(i, data, 42)
        assert again.expected == inc[i].expected
        assert [b.sources for b in again.batches] == [b.sources for b in inc[i].batches]
        assert inc[i].title and inc[i].situation and inc[i].proof and inc[i].expected


def test_every_cdc_event_has_the_mandatory_envelope(inc):
    for i in IDS:
        for b in inc[i].batches:
            if b.mode != "CDC":
                continue
            for source, rows in b.sources.items():
                assert source in CDC_SOURCES
                for e in rows:
                    assert all(name in e for name in ENVELOPE), (i, source)
                    assert e["op"] in CDC_OPS and e["batch_id"] == b.batch_id
                    assert e["entity_key"] == entity_key(source, e) != ""
                    assert e["schema_version"] == b.schema_version


def test_make_event_rejects_bad_input():
    with pytest.raises(ValueError):
        make_event("stores", {}, op="I", version=1, batch_id="B", ingested_at=None)
    with pytest.raises(ValueError):
        make_event("orders", {}, op="X", version=1, batch_id="B", ingested_at=None)


def test_i01_replay_is_identical_and_state_is_stable(tmp_path, inc):
    first, second = inc["I01"].batches
    assert first.sources == second.sources and second.file_id == "B0002_CDC_REPLAY"
    write_incident(inc["I01"], tmp_path)
    m = load_manifest(tmp_path)
    sums = {}
    for b in m["batches"]:
        sums.setdefault(b["source"], []).append(b["checksum"])
    assert all(len(v) == 2 and v[0] == v[1] for v in sums.values())
    events = _events(inc["I01"], "order_lines")
    assert len(events) == 6 and current_state(events) == current_state(events[:3])
    assert inc["I01"].expected["new_orders"] == len(current_state(_events(inc["I01"], "orders")))


def test_i02_version_4_wins_over_late_version_3(inc):
    i = inc["I02"]
    first = [e["source_version"] for e in _events(i, "order_lines", "B0002_CDC")]
    late = [e["source_version"] for e in _events(i, "order_lines", "B0003_CDC")]
    assert first == [2, 4] and late == [3]
    state = current_state(_events(i, "order_lines"))
    (final,) = state.values()
    assert final["source_version"] == i.expected["final_version"] == 4
    assert str(final["unit_price_ht"]) == i.expected["final_unit_price_ht"]
    assert len(state) == 1


def test_i03_old_correction_targets_one_line_and_reallocates(data, inc):
    i = inc["I03"]
    (ev,) = _events(i, "order_lines")
    key = i.expected["line"]
    base = next(x for x in data["order_lines"] if (x["order_id"], x["line_id"]) == (key["order_id"], key["line_id"]))
    assert ev["source_version"] == base["source_version"] + 1 and ev["op"] == "U"
    assert ev["unit_price_ht"] > base["unit_price_ht"]
    assert i.expected["allocation_changed_lines"]
    assert set(i.expected["net_before"]) == set(i.expected["lines_to_reallocate"])
    assert i.expected["closing_v1_must_stay_unchanged"] is True
    assert i.expected["closed_month"] in i.expected["months_to_restate"]


def test_i04_reference_data_arrives_after_the_invoices(data, inc):
    i = inc["I04"]
    catalog = {v["product_id"] for v in data["product_versions"]}
    crm = {c["customer_id"] for c in data["crm_customers"]}
    assert "P9001" not in catalog and "C99001" not in crm
    assert {e["product_id"] for e in _events(i, "order_lines", "B0002_CDC")} == {"P9001"}
    assert {e["customer_id"] for e in _events(i, "orders", "B0002_CDC")} == {"C99001"}
    assert _events(i, "product_versions", "B0003_CDC")[0]["product_id"] == "P9001"
    assert _events(i, "customer_segment_events", "B0003_CDC")[0]["customer_id"] == "C99001"
    assert not _events(i, "product_versions", "B0002_CDC")


def test_i05_retroactive_cost_splits_the_version_without_gap_or_overlap(data, inc):
    i = inc["I05"]
    closed, opened = _events(i, "product_versions")
    old_to = i.expected["old_version_to"]
    assert closed["op"] == "U" and opened["op"] == "I"
    assert closed["effective_to"] == opened["effective_from"]
    assert opened["effective_to"] == (date.fromisoformat(old_to) if old_to else None)
    assert opened["unit_cost"] > closed["unit_cost"]
    assert closed["entity_key"] != opened["entity_key"]
    assert closed["source_version"] == 2 and opened["source_version"] == 1
    assert i.expected["impacted_line_count"] == len(i.expected["impacted_lines"])


def test_i06_two_returns_exceed_the_invoiced_quantity(data, inc):
    i = inc["I06"]
    rows = _events(i, "returns")
    key = i.expected["line"]
    line = next(x for x in data["order_lines"] if (x["order_id"], x["line_id"]) == (key["order_id"], key["line_id"]))
    assert len(rows) == 2 and all(r["status"] == "ACCEPTED" for r in rows)
    assert sum(r["qty_returned"] for r in rows) > line["qty_invoiced"]
    assert all(r["qty_returned"] <= line["qty_invoiced"] for r in rows)
    assert not any((r["order_id"], r["line_id"]) == (key["order_id"], key["line_id"]) for r in data["returns"])


def test_i07_schema_changes_are_written_as_described(tmp_path, inc):
    i = inc["I07"]
    assert [b.schema_version for b in i.batches] == ["1.1", "2.0", "1.0"]
    write_incident(i, tmp_path)
    with open(tmp_path / "orders" / "orders__B0002_CDC.jsonl", encoding="utf-8") as f:
        rec = json.loads(f.readline())
    assert "loyalty_points" in rec and rec["op"] == "U"
    with open(tmp_path / "order_lines" / "order_lines__B0003_CDC.csv", encoding="utf-8", newline="") as f:
        header = csv.DictReader(f).fieldnames
    assert "unit_price" in header and "unit_price_ht" not in header
    with open(tmp_path / "order_lines" / "order_lines__B0004_CDC.csv", encoding="utf-8", newline="") as f:
        assert {r["qty_invoiced"] for r in csv.DictReader(f)} == {"deux"}
    assert verify_manifest(tmp_path) == []


def test_i08_delete_then_reactivate(inc):
    i = inc["I08"]
    b1 = _events(i, "order_lines", "B0002_CDC")
    b2 = _events(i, "order_lines", "B0003_CDC")
    assert [(e["source_version"], e["op"]) for e in b1] == [(2, "U"), (3, "U"), (4, "U"), (5, "D")]
    assert [(e["source_version"], e["op"]) for e in b2] == [(6, "I")]
    assert current_state(b1) == {}
    (final,) = current_state(b1 + b2).values()
    assert final["source_version"] == 6 and str(final["unit_price_ht"]) == i.expected["after_B0003_CDC"]["unit_price_ht"]
    assert current_state(b2 + b1) == current_state(b1 + b2)


def test_i09_chf_invoices_have_no_usable_rate(data, inc):
    i = inc["I09"]
    unvalued = i.expected["unvalued"]
    assert unvalued["days_since_last_rate"] > unvalued["max_lookback_days"]
    cur = {e["order_id"]: e["currency"] for e in _events(i, "orders")}
    assert sorted(o for o, c in cur.items() if c == "CHF") == unvalued["orders"]
    assert i.expected["valued"]["currency"] == "EUR" and i.expected["valued"]["orders"]
    assert max(r["rate_date"] for r in data["fx_rates"] if r["currency"] == "CHF") < date(2026, 9, 8)


def test_i10_run_stops_after_ingestion(inc):
    i = inc["I10"]
    assert [b.batch_id for b in i.batches] == ["B0002_CDC", "B0003_CDC"]
    assert i.actions == [{"type": "stop_run", "after_stage": "ingestion", "batch_id": "B0003_CDC"}]
    assert i.expected["stops_after"]["batch_id"] == "B0003_CDC"


def test_i11_merge_map_uses_the_incident_contract(tmp_path, data, inc):
    i = inc["I11"]
    (row,) = i.batches[0].sources["customer_merge_map"]
    assert row["source_customer_id"] != row["canonical_customer_id"]
    crm = {c["customer_id"]: c for c in data["crm_customers"]}
    assert crm[row["source_customer_id"]]["country"] == crm[row["canonical_customer_id"]]["country"]
    assert i.expected["identified_buyers_after"] == i.expected["identified_buyers_before"] - 1
    write_incident(i, tmp_path)
    with open(tmp_path / "customer_merge_map" / "customer_merge_map__B0002_FULL.csv", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    assert reader.fieldnames == column_names("customer_merge_map") and len(rows) == 1


def test_i12_has_no_data_but_an_action(tmp_path, inc):
    i = inc["I12"]
    assert i.batches == [] and i.actions[0]["type"] == "rename_mart_column"
    custom = build_incident("I12", {}, 42, {"mart": "m", "column": "c", "new_name": "d"})
    assert custom.actions[0] == {"type": "rename_mart_column", "mart": "m", "column": "c", "new_name": "d"}
    write_incident(i, tmp_path)
    assert load_manifest(tmp_path)["batches"] == [] and verify_manifest(tmp_path) == []


@pytest.mark.parametrize("incident_id", IDS)
def test_write_incident_manifest_and_files(tmp_path, inc, incident_id):
    path = write_incident(inc[incident_id], tmp_path)
    m = load_manifest(tmp_path)
    assert path.name == "manifest.json" and verify_manifest(tmp_path) == []
    assert m["scenario"] == incident_id and m["incident"]["id"] == incident_id
    assert m["base_batch"] == "B0001_FULL" and m["expected"] == json.loads(json.dumps(inc[incident_id].expected))
    for b in m["batches"]:
        assert b["rows"] > 0 and b["ingested_at"].endswith("Z") and b["mode"] in ("CDC", "FULL")
        assert file_checksum(tmp_path / b["file_path"]) == b["checksum"]


def test_envelope_is_kept_in_parquet(tmp_path, inc):
    write_incident(inc["I05"], tmp_path)
    table = pq.read_table(tmp_path / "product_versions" / "product_versions__B0002_CDC.parquet")
    assert {"op", "entity_key", "source_version", "batch_id", "ingested_at"} <= set(table.column_names)
    assert sorted(table.column("op").to_pylist()) == ["I", "U"]


def test_cli_incident_needs_a_big_profile(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["--profile", "MICRO", "--scenario", "I01", "--output-dir", str(tmp_path)])
    with pytest.raises(KeyError):
        build_incident("I99", {}, 42)
