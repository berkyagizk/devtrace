"""SQLite decision records and GitHub commit evidence.

Adapted from DevTrace's decision routes and persistent storage. This standalone
core intentionally does not include the web/mobile application's authentication
or deployment configuration.
"""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

VALID_STATUSES = frozenset(
    {"proposed", "accepted", "rejected", "deprecated", "superseded"}
)

COMMIT_PATTERN = re.compile(
    r"https://github\.com/[A-Za-z0-9-]+/"
    r"[A-Za-z0-9_.-]+/commit/([a-fA-F0-9]{40})/?"
)


def parse_commit_url(url: str) -> dict[str, str]:
    """Validate the shape of a commit URL; no network verification is performed."""
    if not isinstance(url, str):
        raise ValueError("Commit URL must be text.")
    url = url.strip()
    match = COMMIT_PATTERN.fullmatch(url)
    if match is None:
        raise ValueError("Enter a GitHub commit URL with a full 40-character SHA.")
    return {"url": url.removesuffix("/"), "sha": match.group(1).lower()}


def _required(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must not be blank.")
    return value.strip()


class DecisionStore:
    """Persist decisions by local workspace owner in a caller-selected SQLite file.

    Owner is a namespace, not authentication or authorization. The caller is
    responsible for controlling access to the database and choosing the owner.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        if str(path) == ":memory:":
            raise ValueError("Use a file path; the store opens a connection per operation.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS decisions (
                    decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner TEXT NOT NULL,
                    title TEXT NOT NULL,
                    reasoning TEXT NOT NULL,
                    alternatives TEXT NOT NULL,
                    status TEXT NOT NULL,
                    commits_json TEXT NOT NULL DEFAULT '[]'
                )
                """
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS decisions_owner_id "
                "ON decisions (owner, decision_id)"
            )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _record(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "decision_id": row["decision_id"],
            "title": row["title"],
            "reasoning": row["reasoning"],
            "alternatives": row["alternatives"],
            "status": row["status"],
            "commits": json.loads(row["commits_json"]),
        }

    def create(
        self,
        owner: str,
        *,
        title: str,
        reasoning: str,
        alternatives: str,
        status: str = "proposed",
    ) -> int:
        """Create a decision and return its identifier."""
        owner = _required(owner, "owner")
        title = _required(title, "title")
        reasoning = _required(reasoning, "reasoning")
        alternatives = _required(alternatives, "alternatives")
        if not isinstance(status, str) or status not in VALID_STATUSES:
            raise ValueError("Invalid decision status.")
        with closing(self._connect()) as db, db:
            cursor = db.execute(
                """
                INSERT INTO decisions (owner, title, reasoning, alternatives, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (owner, title, reasoning, alternatives, status),
            )
            return int(cursor.lastrowid)

    def list(self, owner: str) -> list[dict[str, Any]]:
        """Return only records in a selected local workspace."""
        owner = _required(owner, "owner")
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT * FROM decisions WHERE owner = ? ORDER BY decision_id",
                (owner,),
            ).fetchall()
        return [self._record(row) for row in rows]

    def get(self, owner: str, decision_id: int) -> dict[str, Any]:
        """Retrieve an owned record without revealing whether other owners have it."""
        owner = _required(owner, "owner")
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT * FROM decisions WHERE owner = ? AND decision_id = ?",
                (owner, decision_id),
            ).fetchone()
        if row is None:
            raise KeyError("Decision not found in this workspace.")
        return self._record(row)

    def link_commit(self, owner: str, decision_id: int, url: str) -> dict[str, str]:
        """Attach syntactically valid evidence, avoiding duplicate URLs."""
        owner = _required(owner, "owner")
        commit = parse_commit_url(url)
        with closing(self._connect()) as db, db:
            # Read and update under a write lock to avoid lost concurrent links.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT commits_json FROM decisions WHERE owner = ? AND decision_id = ?",
                (owner, decision_id),
            ).fetchone()
            if row is None:
                raise KeyError("Decision not found in this workspace.")
            commits = json.loads(row["commits_json"])
            if not any(item["url"].rstrip("/") == commit["url"] for item in commits):
                commits.append(commit)
                db.execute(
                    "UPDATE decisions SET commits_json = ? WHERE owner = ? AND decision_id = ?",
                    (json.dumps(commits), owner, decision_id),
                )
        return commit

    def delete_workspace(self, owner: str) -> int:
        """Delete decisions for a selected local workspace, returning the row count."""
        owner = _required(owner, "owner")
        with closing(self._connect()) as db, db:
            return db.execute(
                "DELETE FROM decisions WHERE owner = ?", (owner,)
            ).rowcount
