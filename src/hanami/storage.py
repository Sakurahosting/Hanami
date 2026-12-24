"""Remembers every commit, so none is lost on restart or asked about twice."""

import sqlite3
from dataclasses import astuple, dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS commits (
    id        INTEGER PRIMARY KEY,
    repo      TEXT NOT NULL,
    branch    TEXT NOT NULL,
    sha       TEXT NOT NULL,
    message   TEXT NOT NULL,
    url       TEXT NOT NULL,
    author    TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    dm_sent   INTEGER NOT NULL DEFAULT 0,
    status    TEXT NOT NULL DEFAULT 'pending',
    UNIQUE (repo, sha)
)
"""
COLUMNS = "repo, branch, sha, message, url, author, timestamp"


@dataclass(frozen=True)
class Commit:
    """A commit. The fields are in the same order as COLUMNS."""

    repo: str
    branch: str
    sha: str
    message: str
    url: str
    author: str
    timestamp: str


class Storage:
    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # isolation_level=None saves every change right away.
        self._db = sqlite3.connect(path, isolation_level=None)
        self._db.execute(SCHEMA)

    def close(self) -> None:
        self._db.close()

    def add(self, commit: Commit) -> bool:
        """Save a commit. Returns False if it was already known."""
        cursor = self._db.execute(
            f"INSERT OR IGNORE INTO commits ({COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
            astuple(commit),
        )
        return cursor.rowcount == 1

    def get(self, commit_id: int) -> Commit | None:
        row = self._db.execute(
            f"SELECT {COLUMNS} FROM commits WHERE id = ?", (commit_id,)
        ).fetchone()
        return Commit(*row) if row else None

    def unsent(self) -> list[tuple[int, Commit]]:
        """Commits the owner has not been asked about yet, oldest first."""
        rows = self._db.execute(
            f"SELECT id, {COLUMNS} FROM commits WHERE dm_sent = 0 ORDER BY id"
        )
        return [(row[0], Commit(*row[1:])) for row in rows]

    def mark_sent(self, commit_id: int) -> None:
        self._db.execute("UPDATE commits SET dm_sent = 1 WHERE id = ?", (commit_id,))

    def decide(self, commit_id: int, status: str) -> bool:
        """Accept or reject a commit. Returns False if that was already done."""
        cursor = self._db.execute(
            "UPDATE commits SET status = ? WHERE id = ? AND status = 'pending'",
            (status, commit_id),
        )
        return cursor.rowcount == 1

    def reopen(self, commit_id: int) -> None:
        self._db.execute(
            "UPDATE commits SET status = 'pending' WHERE id = ?", (commit_id,)
        )
