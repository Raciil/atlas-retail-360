import csv
import json

import pytest

from generator import cli
from generator.anomalies import inject, write_perturbed
from generator.config import Profile
from generator.manifest import build_manifest, write_manifest
from oracles.invariants import check_dataset, main

SPEC = Profile("TEST", 600, 200, 60, 0, 120)


@pytest.fixture(scope="module")
def data():
    return cli.build_all(42, SPEC)


def _write_clean(data, folder):
    results = cli.write_all(data, folder)
    write_manifest(build_manifest(results, 42, "TEST", "clean"), folder)


def _rewrite_csv(path, change):
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    change(rows)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _refresh_manifest(folder):
    """Re-record checksums so that only the invariant (not the checksum) is under test."""
    from generator.writers import file_checksum
    path = folder / "manifest.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    for b in m["batches"]:
        b["checksum"] = file_checksum(folder / b["file_path"])
    path.write_text(json.dumps(m), encoding="utf-8")


def test_clean_dataset_has_no_violation(tmp_path, data):
    _write_clean(data, tmp_path)
    assert check_dataset(tmp_path) == []
    assert main(["--dir", str(tmp_path)]) == 0


def test_invoiced_quantity_above_ordered_is_detected(tmp_path, data):
    _write_clean(data, tmp_path)
    path = tmp_path / "order_lines" / "order_lines__B0001_FULL.csv"

    def change(rows):
        row = next(r for r in rows if int(r["qty_invoiced"]) > 0)
        row["qty_invoiced"] = str(int(row["qty_ordered"]) + 3)

    _rewrite_csv(path, change)
    _refresh_manifest(tmp_path)
    assert any("qty_invoiced out of range" in p for p in check_dataset(tmp_path))


def test_missing_fx_day_is_detected(tmp_path, data):
    _write_clean(data, tmp_path)
    path = tmp_path / "fx_rates" / "fx_rates__B0001_FULL.csv"
    _rewrite_csv(path, lambda rows: rows.pop(10))
    _refresh_manifest(tmp_path)
    assert any("gap in the" in p for p in check_dataset(tmp_path))


def test_changed_file_breaks_the_manifest_check(tmp_path, data):
    _write_clean(data, tmp_path)
    with open(tmp_path / "stores" / "stores__B0001_FULL.csv", "ab") as f:
        f.write(b"\n")
    assert any(p.startswith("manifest: checksum differs") for p in check_dataset(tmp_path))
    assert main(["--dir", str(tmp_path)]) == 1


def test_perturbed_dataset_is_flagged(tmp_path, data):
    perturbed, log = inject(data, 42)
    results = write_perturbed(perturbed, tmp_path)
    manifest = build_manifest(results, 42, "TEST", "perturbed")
    manifest["anomalies"] = log
    write_manifest(manifest, tmp_path)
    assert len(check_dataset(tmp_path)) >= 3


def test_unreadable_folder_is_reported(tmp_path):
    assert check_dataset(tmp_path / "nothing")[0].startswith("files:")
