"""Manifest: the delivery note of a generation run.

One entry per file written: batch id, source, FULL/CDC mode, schema version,
file name, row count, checksum and simulation order. The list of injected
anomalies is empty for the clean dataset (anomalies.py will fill it later).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from generator.contracts import SCHEMA_VERSION


def file_checksum(path: Path) -> str:
    """Return the SHA-256 checksum of a file."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

MANIFEST_NAME = "manifest.json"


def build_manifest(results: list[dict], seed: int, profile: str, scenario: str,
                   generated_at: datetime | None = None) -> dict:
    """Build the manifest from the file infos returned by write_source."""
    generated_at = generated_at or datetime.now(timezone.utc)
    batches = []
    for order, r in enumerate(results, start=1):
        batches.append({
            "sim_order": order,
            "batch_id": r["batch_id"],
            "source": r["source"],
            "mode": r.get("mode", "FULL"),
            "schema_version": SCHEMA_VERSION,
            "format": r["fmt"],
            "file_name": r["file_name"],
            "file_path": f'{r["source"]}/{r["file_name"]}',
            "rows": r["rows"],
            "checksum": r["checksum"],
        })
    return {
        "seed": seed,
        "profile": profile,
        "scenario": scenario,
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "anomalies": [],
        "batches": batches,
    }


def write_manifest(manifest: dict, out_dir: Path) -> Path:
    path = Path(out_dir) / MANIFEST_NAME
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return path


def load_manifest(out_dir: Path) -> dict:
    with open(Path(out_dir) / MANIFEST_NAME, encoding="utf-8") as f:
        return json.load(f)


def content_view(manifest: dict) -> dict:
    """Manifest without the non-deterministic generation timestamp (for comparisons)."""
    return {k: v for k, v in manifest.items() if k != "generated_at"}


def verify_manifest(out_dir: Path) -> list[str]:
    """Check every listed file exists and still has its recorded checksum."""
    out_dir = Path(out_dir)
    problems: list[str] = []
    for b in load_manifest(out_dir)["batches"]:
        path = out_dir / b["file_path"]
        if not path.exists():
            problems.append(f"missing:{b['file_path']}")
        elif file_checksum(path) != b["checksum"]:
            problems.append(f"checksum:{b['file_path']}")
    return problems