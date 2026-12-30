"""Google sign-in, login sessions and per-user usage limits.

Google is the only way into the team's workspace, and only for the addresses in
ALLOWED_EMAILS. The optional demo (demo.py) gives visitors a workspace of their own.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import requests
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token

from . import db

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"

COOKIE = "ticketrouter_session"
FLOW_COOKIE = "ticketrouter_signin"
CALLBACK_PATH = "/api/auth/callback"
SESSION_DAYS = 7
DEMO = "demo:"  # How the google_id of a demo visitor starts.
DEMO_RUNS_PER_VISITOR = 5
DEMO_RUNS_PER_MINUTE = 3  # For all visitors together.
FLOW_SECONDS = 600

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/api/auth")


# Settings --------------------------------------------------------------------


def google_client() -> tuple[str, str] | None:
    client = os.getenv("GOOGLE_CLIENT_ID", "").strip(), os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    return client if all(client) else None


def allowed_emails() -> set[str]:
    return {e.strip().lower() for e in os.getenv("ALLOWED_EMAILS", "").split(",") if e.strip()}


def is_allowed(email: str) -> bool:
    """Exact addresses, or a whole domain written as @example.com."""
    email = email.lower()
    return bool({email, "@" + email.rpartition("@")[2]} & allowed_emails())


def demo_runs_per_day() -> int:
    """AI runs a day for all demo visitors together. Zero turns the demo off."""
    return int(os.getenv("DEMO_RUNS_PER_DAY", "").strip() or 0)


def site_url(request: Request) -> str:
    return (os.getenv("PUBLIC_URL", "").strip() or str(request.base_url)).rstrip("/")


# Sessions --------------------------------------------------------------------


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(google_id: str, email: str, days: int = SESSION_DAYS) -> str:
    """Create or update the user and return a new session token."""
    token = secrets.token_urlsafe(32)
    expires = db.now() + timedelta(days=days)
    with db.connect() as c:
        c.execute("DELETE FROM sessions WHERE expires_at < ?", (db.now().isoformat(),))
        # Google's ID is permanent; the email address on an account can change.
        user_id = c.execute(
            """INSERT INTO users (google_id, email) VALUES (?, ?)
               ON CONFLICT (google_id) DO UPDATE SET email = excluded.email RETURNING id""",
            (google_id, email.lower()),
        ).fetchone()["id"]
        c.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (_token_hash(token), user_id, expires.isoformat()),
        )
    return token


def find_user(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    with db.connect() as c:
        row = c.execute(
            """SELECT users.id, users.email, users.google_id FROM sessions
               JOIN users ON users.id = sessions.user_id
               WHERE token_hash = ? AND expires_at > ?""",
            (_token_hash(token), db.now().isoformat()),
        ).fetchone()
    if row is None:
        return None
    is_demo = row["google_id"].startswith(DEMO)
    # Checked every time, so removing an address, or ending the demo, signs people out.
    if not (demo_runs_per_day() if is_demo else is_allowed(row["email"])):
        return None
    workspace = row["google_id"] if is_demo else db.TEAM
    return {"id": row["id"], "email": row["email"], "demo": is_demo, "workspace": workspace}


def current_user(ticketrouter_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    user = find_user(ticketrouter_session)
    if user is None:
        raise HTTPException(401, "Sign in to continue.")
    return user


def team_member(user: dict = Depends(current_user)) -> dict[str, Any]:
    if user["demo"]:
        raise HTTPException(403, "This isn't part of the demo.")
    return user


@router.get("/me")
def me(ticketrouter_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    user = find_user(ticketrouter_session)
    missing = [
        name
        for name in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "ALLOWED_EMAILS")
        if not os.getenv(name, "").strip()
    ]
    return {
        "email": user["email"] if user else None,
        "demo": bool(user and user["demo"]),
        "demo_available": demo_runs_per_day() > 0,
        "missing_settings": missing,
    }


@router.post("/logout")
def logout(response: Response, ticketrouter_session: str | None = Cookie(default=None)) -> dict:
    if ticketrouter_session:
        with db.connect() as c:
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(ticketrouter_session),))
    response.delete_cookie(COOKIE)
    return {}


# Google sign-in --------------------------------------------------------------


def exchange_code(code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
    """Swap Google's one-time code for the person's verified identity."""
    client_id, client_secret = google_client()
    response = requests.post(
        GOOGLE_TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": verifier,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
        },
        timeout=15,
    )
    response.raise_for_status()
    # Checks the signature, the expiry, the issuer and that it is meant for us.
    return id_token.verify_oauth2_token(
        response.json()["id_token"], GoogleRequest(), client_id, clock_skew_in_seconds=10
    )


@router.get("/login")
def login(request: Request) -> RedirectResponse:
    client = google_client()
    if client is None:
        return RedirectResponse("/?signin=not_set_up", 303)

    flow = {name: secrets.token_urlsafe(32) for name in ("state", "nonce", "verifier")}
    challenge = base64.urlsafe_b64encode(hashlib.sha256(flow["verifier"].encode()).digest())
    query = {
        "client_id": client[0],
        "redirect_uri": site_url(request) + CALLBACK_PATH,
        "response_type": "code",
        "scope": "openid email",
        "state": flow["state"],
        "nonce": flow["nonce"],
        "code_challenge": challenge.rstrip(b"=").decode(),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    response = RedirectResponse(f"{GOOGLE_AUTH_URL}?{urlencode(query)}", 303)
    # "lax", because Google sends the person back from another site.
    response.set_cookie(
        FLOW_COOKIE,
        base64.urlsafe_b64encode(json.dumps(flow).encode()).decode(),
        max_age=FLOW_SECONDS,
        path=CALLBACK_PATH,
        httponly=True,
        samesite="lax",
        secure=site_url(request).startswith("https"),
    )
    return response


@router.get("/callback")
def callback(
    request: Request,
    code: str = "",
    state: str = "",
    error: str = "",
    ticketrouter_signin: str = Cookie(default=""),
) -> RedirectResponse:
    def finish(problem: str = "") -> RedirectResponse:
        response = RedirectResponse(f"/?signin={problem}" if problem else "/", 303)
        response.delete_cookie(FLOW_COOKIE, path=CALLBACK_PATH)
        return response

    if error:
        return finish("cancelled")
    try:
        flow = json.loads(base64.urlsafe_b64decode(ticketrouter_signin))
        expected, nonce, verifier = flow["state"], flow["nonce"], flow["verifier"]
    except (ValueError, KeyError, TypeError):
        return finish("expired")
    if not (code and google_client() and hmac.compare_digest(state.encode(), expected.encode())):
        return finish("expired")

    try:
        identity = exchange_code(code, verifier, site_url(request) + CALLBACK_PATH)
        if not hmac.compare_digest(str(identity.get("nonce", "")).encode(), nonce.encode()):
            raise ValueError("The nonce does not match.")
    except Exception as exc:
        logger.warning("Google sign-in failed: %s", type(exc).__name__)
        return finish("failed")

    email = identity.get("email", "")
    if not identity.get("email_verified") or not is_allowed(email):
        return finish("not_allowed")

    response = finish()
    response.set_cookie(
        COOKIE,
        start_session(identity["sub"], email),
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        samesite="strict",
        secure=site_url(request).startswith("https"),
    )
    return response


# Usage limits ----------------------------------------------------------------


def limits() -> tuple[int, int]:
    return int(os.getenv("RUNS_PER_MINUTE", "4")), int(os.getenv("RUNS_PER_DAY", "100"))


def spend_run(user: dict = Depends(current_user)) -> dict:
    """Count one AI run, or refuse it when the user is over a limit."""
    per_minute, per_day = limits()
    current: datetime = db.now()
    with db.connect() as c:
        c.execute("BEGIN IMMEDIATE")  # Two requests can't both take the last run.
        c.execute("DELETE FROM runs WHERE at < ?", ((current - timedelta(days=2)).isoformat(),))

        def used(since: timedelta) -> int:
            return c.execute(
                "SELECT COUNT(*) FROM runs WHERE user_id = ? AND at > ?",
                (user["id"], (current - since).isoformat()),
            ).fetchone()[0]

        def used_by_demo(since: timedelta) -> int:
            return c.execute(
                "SELECT COUNT(*) FROM runs JOIN users ON users.id = user_id WHERE google_id LIKE ? AND at > ?",
                (DEMO + "%", (current - since).isoformat()),
            ).fetchone()[0]

        if user["demo"]:
            if used(timedelta(days=1)) >= DEMO_RUNS_PER_VISITOR:
                raise HTTPException(429, f"The demo includes {DEMO_RUNS_PER_VISITOR} AI runs, and you've used them all.")
            if used_by_demo(timedelta(days=1)) >= demo_runs_per_day():
                raise HTTPException(429, "The demo has used its AI runs for today. You can still look around.")
            if used_by_demo(timedelta(minutes=1)) >= DEMO_RUNS_PER_MINUTE:
                raise HTTPException(429, "The demo is busy. Wait a minute, then try again.")
        if used(timedelta(minutes=1)) >= per_minute:
            raise HTTPException(429, f"You can start {per_minute} AI runs a minute. Wait a moment, then try again.")
        if used(timedelta(days=1)) >= per_day:
            raise HTTPException(429, f"You've used your {per_day} AI runs for the last 24 hours. Try again later.")
        c.execute("INSERT INTO runs (user_id, at) VALUES (?, ?)", (user["id"], current.isoformat()))
    return user
