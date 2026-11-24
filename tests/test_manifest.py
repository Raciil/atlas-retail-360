import json

import pytest

from generator import cli
from generator.config import Profile
from generator.contracts import CONTRACTS, SCHEMA_VERSION
from generator.manifest import (
    MANIFEST_NAME,
    build_manifest,
    content_view,
    load_manifest,
    verify_manifest,
    write_manifest,
)

SPEC = Profile("TEST", 200, 100, 60, 0, 120)


@pytest.fixture(scope="module")
def data():
    return cli.build_all(42, SPEC)


def _run(data, out_dir):
    results = cli.write_all(data, out_dir)
    manifest = build_manifest(results, 42, "TEST", "clean")
    write_manifest(manifest, out_dir)
    return manifest


def test_manifest_lists_every_source_in_order(tmp_path, data):
    m = _run(data, tmp_path)
    assert {b["source"] for b in m["batches"]} == set(CONTRACTS)
    assert [b["sim_order"] for b in m["batches"]] == list(range(1, 15))
    assert all(b["mode"] == "FULL" and b["schema_version"] == SCHEMA_VERSION for b in m["batches"])
    assert m["anomalies"] == [] and m["seed"] == 42


def test_manifest_rows_and_checksums_match_files(tmp_path, data):
    m = _run(data, tmp_path)
    for b in m["batches"]:
        assert b["rows"] == len(data[b["source"]])
        assert len(b["checksum"]) == 64
        assert (tmp_path / b["file_path"]).exists()


def test_manifest_json_roundtrip(tmp_path, data):
    m = _run(data, tmp_path)
    assert (tmp_path / MANIFEST_NAME).exists()
    assert load_manifest(tmp_path) == json.loads(json.dumps(m))


def test_verify_ok_then_detects_changed_file(tmp_path, data):
    _run(data, tmp_path)
    assert verify_manifest(tmp_path) == []
    with open(tmp_path / "stores" / "stores__B0001_FULL.csv", "ab") as f:
        f.write(b"x")
    assert verify_manifest(tmp_path) == ["checksum:stores/stores__B0001_FULL.csv"]


def test_verify_detects_missing_file(tmp_path, data):
    _run(data, tmp_path)
    (tmp_path / "orders" / "orders__B0001_FULL.jsonl").unlink()
    assert verify_manifest(tmp_path) == ["missing:orders/orders__B0001_FULL.jsonl"]


def test_same_seed_same_manifest_content(tmp_path, data):
    a = _run(data, tmp_path / "a")
    b = _run(cli.build_all(42, SPEC), tmp_path / "b")
    assert content_view(a) == content_view(b)