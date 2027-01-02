"""Raw trace: one record per raw line, with a hash that matches its payload."""
import hashlib
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
spec = importlib.util.spec_from_file_location("preuves", ROOT / "tools" / "preuves.py")
preuves = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preuves)


def test_raw_records_keep_every_line_as_it_is(tmp_path):
    clean = tmp_path / "clean" / "orders"
    incident = tmp_path / "I01" / "order_lines"
    clean.mkdir(parents=True)
    incident.mkdir(parents=True)
    (clean / "o.jsonl").write_text('{"a": "12,5O"}\n{"a": 2}\n', encoding="utf-8")
    (incident / "l.csv").write_text("id,price\nL1,12\n", encoding="utf-8")
    records = list(preuves.raw_records(tmp_path))
    assert [(r["file_name"], r["row_number"], r["payload"]) for r in records] == [
        ("o.jsonl", 1, '{"a": "12,5O"}'), ("o.jsonl", 2, '{"a": 2}'), ("I01/l.csv", 1, "L1,12")]
    assert records[2]["record_hash"] == hashlib.sha256(b"L1,12").hexdigest()
