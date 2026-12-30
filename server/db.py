"""SQLite storage for users, sessions, usage and triaged tickets."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

# Each ticket belongs to one workspace: the team's, or a demo visitor's own.
TEAM = "team"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    google_id TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    user_id INTEGER NOT NULL REFERENCES users(id),
    at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_user_at ON runs(user_id, at);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    created_by TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    product TEXT,
    plan_tier TEXT,
    ai TEXT NOT NULL,
    flags TEXT NOT NULL,
    category TEXT NOT NULL,
    urgency TEXT NOT NULL,
    team TEXT NOT NULL,
    reply TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'to_review',
    corrected INTEGER NOT NULL DEFAULT 0,
    reviewed_by TEXT,
    reviewed_at TEXT,
    embedding BLOB,
    workspace TEXT NOT NULL DEFAULT 'team'
);
CREATE INDEX IF NOT EXISTS tickets_created ON tickets(created_at);
"""


def now() -> datetime:
    return datetime.now(timezone.utc)


def db_path() -> Path:
    return Path(os.getenv("TICKETROUTER_DB") or ROOT / "var" / "ticketrouter.db")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success and roll back on an error."""
    connection = sqlite3.connect(db_path(), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init() -> None:
    db_path().parent.mkdir(parents=True, exist_ok=True)
    with connect() as c:
        c.execute("PRAGMA journal_mode = WAL")
        c.executescript(SCHEMA)
        columns = {row["name"] for row in c.execute("PRAGMA table_info(tickets)")}
        if "workspace" not in columns:  # a database from before the demo existed
            c.execute("ALTER TABLE tickets ADD COLUMN workspace TEXT NOT NULL DEFAULT 'team'")


# Tickets ---------------------------------------------------------------------


def pack(vector: list[float] | None) -> bytes | None:
    """Store embeddings at unit length, so a dot product is the similarity."""
    if not vector:
        return None
    array = np.asarray(vector, dtype=np.float32)
    return (array / np.linalg.norm(array)).tobytes()


def unpack(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def to_ticket(row: sqlite3.Row) -> dict[str, Any]:
    ticket = {key: row[key] for key in row.keys() if key not in ("embedding", "workspace")}
    ticket["ai"] = json.loads(ticket["ai"])
    ticket["flags"] = json.loads(ticket["flags"])
    ticket["corrected"] = bool(ticket["corrected"])
    return ticket


def add_ticket(
    *,
    workspace: str,
    username: str,
    subject: str,
    body: str,
    product: str | None,
    plan_tier: str | None,
    ai: dict[str, Any],
    flags: list[str],
    embedding: list[float] | None,
) -> dict[str, Any]:
    with connect() as c:
        row = c.execute(
            """INSERT INTO tickets (created_at, created_by, subject, body, product,
                   plan_tier, ai, flags, category, urgency, team, reply, embedding, workspace)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING *""",
            (
                now().isoformat(), username, subject, body, product, plan_tier,
                json.dumps(ai), json.dumps(flags), ai["category"], ai["urgency"],
                ai["recommended_team"], ai["draft_response"], pack(embedding), workspace,
            ),
        ).fetchone()
        return to_ticket(row)


def get_ticket(workspace: str, ticket_id: int) -> dict[str, Any] | None:
    with connect() as c:
        row = c.execute("SELECT * FROM tickets WHERE id = ? AND workspace = ?", (ticket_id, workspace)).fetchone()
    return to_ticket(row) if row else None


def list_tickets(workspace: str, limit: int = 500) -> list[dict[str, Any]]:
    """Open work first, most urgent first, then newest."""
    with connect() as c:
        rows = c.execute(
            """SELECT * FROM tickets WHERE workspace = ?
               ORDER BY status = 'closed', urgency, created_at DESC LIMIT ?""",
            (workspace, limit),
        ).fetchall()
    return [to_ticket(row) for row in rows]


def review_ticket(
    workspace: str, ticket_id: int, username: str, category: str, urgency: str, team: str, reply: str
) -> dict[str, Any] | None:
    ticket = get_ticket(workspace, ticket_id)
    if ticket is None:
        return None
    ai = ticket["ai"]
    corrected = (category, urgency, team) != (
        ai["category"], ai["urgency"], ai["recommended_team"],
    )
    with connect() as c:
        row = c.execute(
            """UPDATE tickets SET category = ?, urgency = ?, team = ?, reply = ?,
                   status = 'approved', corrected = ?, reviewed_by = ?, reviewed_at = ?
               WHERE id = ? RETURNING *""",
            (category, urgency, team, reply, corrected, username, now().isoformat(), ticket_id),
        ).fetchone()
    return to_ticket(row)


def close_ticket(workspace: str, ticket_id: int) -> dict[str, Any] | None:
    with connect() as c:
        row = c.execute(
            """UPDATE tickets SET status = 'closed'
               WHERE id = ? AND workspace = ? AND status != 'to_review' RETURNING *""",
            (ticket_id, workspace),
        ).fetchone()
    return to_ticket(row) if row else None


def rows_with_embeddings(workspace: str, where: str, params: tuple = ()) -> list[sqlite3.Row]:
    with connect() as c:
        return c.execute(
            f"SELECT * FROM tickets WHERE workspace = ? AND embedding IS NOT NULL AND {where}",
            (workspace, *params),
        ).fetchall()


def recent_rows(workspace: str, minutes: int) -> list[sqlite3.Row]:
    since = (now() - timedelta(minutes=minutes)).isoformat()
    return rows_with_embeddings(workspace, "created_at >= ?", (since,))
