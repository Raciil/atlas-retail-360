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


def test_fingerprints_read_the_current_state_of_an_unchanged_table():
    class Cursor:
        description = [("qty_invoiced",), ("file_name",)]
        queries = []

        def execute(self, query):
            self.queries.append(query)
            if "timestamp as of" in query and "stock_journalier" in query:
                raise RuntimeError("[DELTA_TIMESTAMP_GREATER_THAN_COMMIT] too late")

        def fetchone(self):
            return 1, "2", "3"

    result = preuves.fingerprints(Cursor(), "2027-01-02T16:20:27Z")
    assert len(result) == len(preuves.CRITICAL)
    stock = [q for q in Cursor.queries if "stock_journalier" in q]
    assert "timestamp as of" in stock[-2] and "timestamp as of" not in stock[-1]
    assert not any("file_name" in q for q in Cursor.queries)
