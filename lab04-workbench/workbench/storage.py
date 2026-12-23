"""Журнал запусків у SQLite: метрики, оцінки і повні результати."""

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('ask', 'team')),
    created TEXT NOT NULL,
    input TEXT NOT NULL,
    output TEXT,
    model TEXT,
    llm_calls INTEGER,
    tokens INTEGER,
    seconds REAL,
    stop_reason TEXT,
    rating INTEGER CHECK (rating IN (0, 1)),
    saved_path TEXT,
    details TEXT
)"""
COLUMNS = "id, kind, created, input, model, llm_calls, tokens, seconds, stop_reason, rating, saved_path"


class HistoryStore:
    def __init__(self, path: Path | str):
        self.path = str(path)
        with self._connect() as db:
            db.execute(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:  # фіксує транзакцію або відкочує її після помилки
                yield db
        finally:
            db.close()

    def add(
        self,
        kind: str,
        input_text: str,
        output: str = "",
        llm_calls: int = 0,
        tokens: int = 0,
        seconds: float = 0.0,
        stop_reason: str = "",
        model: str = "",
        details: dict | None = None,
    ) -> str:
        run_id = uuid.uuid4().hex[:12]
        values = (
            run_id, kind, datetime.now().isoformat(timespec="seconds"), input_text, output, model,
            llm_calls, tokens, seconds, stop_reason, json.dumps(details or {}, ensure_ascii=False),
        )  # fmt: skip
        with self._connect() as db:
            db.execute(
                "INSERT INTO runs (id, kind, created, input, output, model, llm_calls, tokens, seconds,"
                " stop_reason, details) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                values,
            )
        return run_id

    def rate(self, run_id: str, rating: int) -> None:
        with self._connect() as db:
            db.execute("UPDATE runs SET rating = ? WHERE id = ?", (rating, run_id))

    def mark_saved(self, run_id: str, path: str) -> None:
        with self._connect() as db:
            db.execute("UPDATE runs SET saved_path = ? WHERE id = ?", (path, run_id))

    def get(self, run_id: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return {**dict(row), "details": json.loads(row["details"])} if row else None

    def list(self, limit: int = 100) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                f"SELECT {COLUMNS} FROM runs ORDER BY created DESC, rowid DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def summary(self, kind: str) -> dict:
        """Середні за одним типом запусків; невдалі запуски рахуємо окремо."""
        with self._connect() as db:
            row = db.execute(
                "SELECT COUNT(*) AS runs, AVG(llm_calls) AS avg_calls, AVG(tokens) AS avg_tokens,"
                " AVG(seconds) AS avg_seconds, AVG(rating) AS positive_share, COUNT(rating) AS rated,"
                " COUNT(saved_path) AS saved FROM runs WHERE kind = ? AND stop_reason != 'error'",
                (kind,),
            ).fetchone()
            errors = db.execute(
                "SELECT COUNT(*) FROM runs WHERE kind = ? AND stop_reason = 'error'", (kind,)
            ).fetchone()[0]
        return {**dict(row), "errors": errors}
