"""SQLite storage for custom policies and anonymous counters. Analysed values never reach this module."""

from __future__ import annotations

import sqlite3
import statistics
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from app.core.config import settings
from app.core.errors import Conflict, NotFound
from app.models.schemas import Finding, Policy, StatsSummary
from app.policies.builtin import BUILTIN_POLICIES

_SCHEMA = """
CREATE TABLE IF NOT EXISTS policies (id TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS counters (day TEXT, kind TEXT, name TEXT, n INTEGER NOT NULL, PRIMARY KEY (day, kind, name));
CREATE TABLE IF NOT EXISTS durations (id INTEGER PRIMARY KEY, ms INTEGER NOT NULL);
"""


class Store:
    def __init__(self, path: Path):
        self._path = path
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            db = sqlite3.connect(self._path)
            try:
                with db:
                    yield db
            finally:
                db.close()

    # --- policies -------------------------------------------------------------------------------------------------
    def policies(self) -> list[Policy]:
        with self._db() as db:
            rows = db.execute("SELECT body FROM policies ORDER BY id").fetchall()
        return [*BUILTIN_POLICIES.values(), *(Policy.model_validate_json(r[0]) for r in rows)]

    def policy(self, policy_id: str) -> Policy:
        found = next((p for p in self.policies() if p.id == policy_id), None)
        if found is None:
            raise NotFound("This privacy policy does not exist.")
        return found

    def save_policy(self, policy: Policy) -> Policy:
        if policy.id in BUILTIN_POLICIES:
            raise Conflict("Built-in policies cannot be changed. Save your version under another name.")
        policy = policy.model_copy(update={"builtin": False})
        with self._db() as db:
            db.execute("INSERT INTO policies VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET body = excluded.body",
                       (policy.id, policy.model_dump_json()))
        return policy

    def delete_policy(self, policy_id: str) -> None:
        if policy_id in BUILTIN_POLICIES:
            raise Conflict("Built-in policies cannot be deleted.")
        with self._db() as db:
            if not db.execute("DELETE FROM policies WHERE id = ?", (policy_id,)).rowcount:
                raise NotFound("This privacy policy does not exist.")

    # --- statistics -----------------------------------------------------------------------------------------------
    def _count(self, db: sqlite3.Connection, kind: str, name: str, n: int = 1) -> None:
        db.execute("INSERT INTO counters VALUES (?, ?, ?, ?) ON CONFLICT(day, kind, name) DO UPDATE SET n = n + excluded.n",
                   (date.today().isoformat(), kind, name, n))

    def record_analysis(self, medium: str, findings: Iterable[Finding], duration_ms: int) -> None:
        with self._db() as db:
            self._count(db, "analysis", medium)
            for f in findings:
                self._count(db, "category", f.category.value)
                self._count(db, "severity", f.severity.value)
            db.execute("INSERT INTO durations (ms) VALUES (?)", (duration_ms,))
            db.execute("DELETE FROM durations WHERE id <= (SELECT MAX(id) FROM durations) - 500")

    def record_protected(self, medium: str) -> None:
        with self._db() as db:
            self._count(db, "protected", medium)

    def stats(self) -> StatsSummary:
        with self._db() as db:
            def grouped(kind: str, column: str = "name") -> dict[str, int]:
                return dict(db.execute(
                    f"SELECT {column}, SUM(n) FROM counters WHERE kind = ? GROUP BY {column} ORDER BY {column}",  # noqa: S608 - column is a literal
                    (kind,)))
            durations = [r[0] for r in db.execute("SELECT ms FROM durations")]
            return StatsSummary(
                analyses=sum(grouped("analysis").values()), files_protected=sum(grouped("protected").values()),
                by_category=grouped("category"), by_severity=grouped("severity"), by_day=grouped("analysis", "day"),
                median_duration_ms=round(statistics.median(durations)) if durations else None)

    def clear_stats(self) -> None:
        with self._db() as db:
            db.executescript("DELETE FROM counters; DELETE FROM durations;")


_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        _store = Store(settings.data_dir / "privacy_mirror.sqlite3")
    return _store
