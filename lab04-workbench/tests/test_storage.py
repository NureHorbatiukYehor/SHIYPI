"""Журнал запусків."""

import sqlite3

import pytest

from workbench.storage import HistoryStore


def test_summary_separates_kinds_ratings_and_errors(tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    good = store.add("team", "a", llm_calls=4, tokens=100, seconds=10, stop_reason="approved")
    bad = store.add("team", "b", llm_calls=8, tokens=300, seconds=30, stop_reason="max_rounds")
    store.add("team", "c", stop_reason="error")
    store.add("ask", "d", llm_calls=2, stop_reason="answered")
    store.rate(good, 1)
    store.rate(bad, 0)
    team = store.summary("team")
    assert (team["runs"], team["errors"], team["avg_calls"], team["avg_seconds"]) == (2, 1, 6, 20)
    assert team["positive_share"] == 0.5 and team["rated"] == 2
    assert store.summary("ask")["positive_share"] is None
    assert [r["input"] for r in store.list()] == ["d", "c", "b", "a"]


def test_schema_rejects_wrong_values(tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    run_id = store.add("ask", "a")
    with pytest.raises(sqlite3.IntegrityError):
        store.rate(run_id, 5)
    with pytest.raises(sqlite3.IntegrityError):
        store.add("chat", "a")
