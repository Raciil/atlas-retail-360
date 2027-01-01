"""Closing versions, with a fake cursor."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("close_month", ROOT / "tools" / "close_month.py")
close_month = importlib.util.module_from_spec(spec)
spec.loader.exec_module(close_month)


class Cursor:
    def __init__(self, done, totals):
        self.done, self.totals, self.queries = done, totals, []
        self.description = [("cause",)]

    def execute(self, query):
        self.queries.append(query)

    def fetchall(self):
        last = self.queries[-1]
        return self.done if "order by certified_at" in last else [("B0001.csv",)]

    def fetchone(self):
        return self.totals


def test_first_closing_is_v1():
    cur = Cursor([], (10, 200, 120, 80))
    assert close_month.close(cur, "2026-01", None, "abc") == "V1"
    assert cur.queries[-1].startswith("insert into workspace.closure.register")


def test_closed_month_needs_a_cause_and_new_totals():
    with pytest.raises(SystemExit):
        close_month.close(Cursor([("V1", 200, 120)], (10, 180, 120, 60)), "2026-01", None, "abc")
    with pytest.raises(SystemExit):
        close_month.close(Cursor([("V1", 200, 120)], (10, 200, 120, 80)), "2026-01", "x", "abc")


def test_restated_closing_never_touches_v1():
    cur = Cursor([("V1", 200, 120)], (10, 180, 120, 60))
    assert close_month.close(cur, "2026-01", "I03", "abc") == "V2"
    assert not any("'V1'" in q for q in cur.queries)
