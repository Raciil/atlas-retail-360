import csv

from generator import cli
from generator.manifest import content_view, load_manifest, verify_manifest

CASES = [f"T{n:02d}" for n in range(1, 11)]


def test_micro_writes_ten_case_folders_with_manifest(tmp_path):
    cli.write_micro(tmp_path)
    for cid in CASES:
        assert (tmp_path / cid / "manifest.json").exists(), cid
        manifest = load_manifest(tmp_path / cid)
        assert manifest["profile"] == "MICRO" and manifest["seed"] == 42


def test_manifests_verify_and_empty_sources_are_skipped(tmp_path):
    written = cli.write_micro(tmp_path)
    for cid in CASES:
        assert verify_manifest(tmp_path / cid) == [], cid
        assert all(r["rows"] > 0 for r in written[cid])
    t01 = {b["source"] for b in load_manifest(tmp_path / "T01")["batches"]}
    assert t01 == {"orders", "order_lines", "product_versions"}
    t05 = {b["source"] for b in load_manifest(tmp_path / "T05")["batches"]}
    assert t05 == {"opening_stock", "stock_movements"}


def test_t01_files_have_the_expected_rows(tmp_path):
    cli.write_micro(tmp_path)
    with open(tmp_path / "T01" / "order_lines" / "order_lines__B0001_FULL.csv",
              encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [r["line_id"] for r in rows] == ["L1", "L2"]
    assert rows[0]["line_discount_ht"] == "20"
    assert rows[0]["invoice_ts"] == "2026-01-10T10:01:00"  # local time, no offset
    t07 = load_manifest(tmp_path / "T07")["batches"]
    assert {b["source"]: b["rows"] for b in t07}["order_lines"] == 3  # three versions kept


def test_micro_files_are_deterministic(tmp_path):
    cli.write_micro(tmp_path / "a")
    cli.write_micro(tmp_path / "b")
    for cid in CASES:
        assert content_view(load_manifest(tmp_path / "a" / cid)) == content_view(
            load_manifest(tmp_path / "b" / cid)
        )


def test_cli_micro_profile_runs(tmp_path, capsys):
    cli.main(["--profile", "MICRO", "--output-dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert "T01" in out and "T10" in out
    assert (tmp_path / "micro" / "clean" / "T01" / "manifest.json").exists()