"""Setup of a new account, with a fake Databricks."""
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("setup_db", ROOT / "tools" / "setup_databricks.py")
setup_db = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_db)


def test_existing_bronze_is_never_erased_without_reset(monkeypatch):
    monkeypatch.setattr(setup_db, "uploads", lambda: [("a", "b")])
    queries, sent = [], []

    def execute(query):
        queries.append(query)
        return [("orders",)] if query.startswith("SHOW") else []

    with pytest.raises(SystemExit):
        setup_db.prepare(execute, lambda *f: sent.append(f))
    assert sent == []
    assert not any("REPLACE" in q or "ALTER" in q for q in queries)
    setup_db.prepare(execute, lambda *f: sent.append(f), reset=True)
    assert sent and queries[-3].startswith("ALTER")


def test_ingestion_files_are_split_in_complete_statements():
    for name in ("bronze_micro.sql", "bronze_standard.sql"):
        found = setup_db.statements(ROOT / "ingestion" / name)
        assert found
        assert all(re.match(r"(CREATE|INSERT|ALTER|SELECT)\b", s, re.I) for s in found), name
