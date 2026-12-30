"""A public demo: visitors get a private workspace with sample tickets.

It is off unless DEMO_RUNS_PER_DAY is set. Visitors never see the team's
tickets or each other's, and everything they add is deleted after a day.
"""

from __future__ import annotations

import json
import secrets
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Cookie, HTTPException, Request, Response

from . import auth, db

NAME = "demo visitor"
MAX_VISITORS = 200  # Kept at the same time, so nobody can fill the disk.
SAMPLES = json.loads(Path(__file__).with_name("demo_tickets.json").read_text(encoding="utf-8"))

router = APIRouter(prefix="/api/auth")


def delete_old_visitors() -> None:
    """Remove visitors whose session is over. Recent runs still count, so they stay."""
    yesterday = (db.now() - timedelta(days=1)).isoformat()
    with db.connect() as c:
        c.execute("DELETE FROM sessions WHERE expires_at < ?", (db.now().isoformat(),))
        gone = """google_id LIKE ? AND id NOT IN (SELECT user_id FROM sessions)
                  AND id NOT IN (SELECT user_id FROM runs WHERE at > ?)"""
        old = c.execute(f"SELECT id, google_id FROM users WHERE {gone}", (auth.DEMO + "%", yesterday)).fetchall()
        for user in old:
            c.execute("DELETE FROM tickets WHERE workspace = ?", (user["google_id"],))
            c.execute("DELETE FROM runs WHERE user_id = ?", (user["id"],))
            c.execute("DELETE FROM users WHERE id = ?", (user["id"],))


@router.post("/demo")
def start_demo(
    request: Request, response: Response, ticketrouter_session: str | None = Cookie(default=None)
) -> dict:
    if not auth.demo_runs_per_day():
        raise HTTPException(404, "The demo is turned off.")
    if auth.find_user(ticketrouter_session):
        return {}
    delete_old_visitors()
    with db.connect() as c:
        visitors = c.execute("SELECT COUNT(*) FROM users WHERE google_id LIKE ?", (auth.DEMO + "%",)).fetchone()[0]
    if visitors >= MAX_VISITORS:
        raise HTTPException(429, "The demo is full right now. Try again tomorrow.")

    workspace = auth.DEMO + secrets.token_urlsafe(16)
    token = auth.start_session(workspace, NAME, days=1)
    for ticket in SAMPLES:
        db.add_ticket(workspace=workspace, username=NAME, embedding=None, **ticket)
    response.set_cookie(
        auth.COOKIE,
        token,
        max_age=86400,
        httponly=True,
        samesite="strict",
        secure=auth.site_url(request).startswith("https"),
    )
    return {}
