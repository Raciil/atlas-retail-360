"""Writers: save rows to CSV / JSONL / Parquet following the source contracts.

Serialization rules:
- Decimal -> plain text ("12.30"), bool -> true/false in CSV
- UTC datetime -> "...Z"; aware local datetime -> "...+01:00"; naive datetime stays naive
- None -> empty CSV cell / JSON null
- extra_columns: columns beyond the contract (additive schema change, CDC envelope)
- rename_columns: {contract_name: name_written} to simulate a breaking schema change (CSV/JSONL)
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from generator.contracts import column_names, get_contract, pyarrow_schema


def to_text(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.isoformat(timespec="seconds")
        if value.utcoffset().total_seconds() == 0:
            return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return value.isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _json_value(value):
    if isinstance(value, (bool, int)) or value is None:
        return value
    return to_text(value)


def _cell(value):
    """One CSV cell: empty for None, int as is, everything else through to_text."""
    if value is None:
        return ""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return to_text(value)


def file_checksum(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_source(name: str, rows: list[dict], out_dir: Path, batch_id: str = "B0001_FULL",
                 extra_columns: tuple[str, ...] | list[str] = (),
                 rename_columns: dict[str, str] | None = None) -> dict:
    """Write one source. Returns file info (used later by the manifest)."""
    contract = get_contract(name)
    cols = column_names(name)
    out_cols = cols + [c for c in extra_columns if c not in cols]
    rename = rename_columns or {}
    header = [rename.get(c, c) for c in out_cols]
    folder = Path(out_dir) / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}__{batch_id}.{contract.fmt}"

    if contract.fmt == "csv":
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=header, lineterminator="\n", extrasaction="raise")
            w.writeheader()
            for r in rows:
                w.writerow({rename.get(c, c): _cell(r.get(c)) for c in out_cols})
    elif contract.fmt == "jsonl":
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps({rename.get(c, c): _json_value(r.get(c)) for c in out_cols},
                                   ensure_ascii=False) + "\n")
    elif contract.fmt == "parquet":
        schema = pyarrow_schema(name)
        for c in out_cols[len(cols):]:
            schema = schema.append(pa.field(c, pa.int64() if c == "source_version" else pa.string()))
        records = []
        for r in rows:
            rec = {}
            for c in out_cols:
                v = r.get(c)
                rec[c] = v if (c in cols or c == "source_version") else to_text(v)
            records.append(rec)
        pq.write_table(pa.Table.from_pylist(records, schema=schema), path)
    else:
        raise ValueError(f"unknown format: {contract.fmt}")

    return {
        "source": name,
        "fmt": contract.fmt,
        "batch_id": batch_id,
        "file_name": path.name,
        "path": str(path),
        "rows": len(rows),
        "checksum": file_checksum(path),
    }
