from urllib.parse import parse_qs, urlsplit

import pytest

from server import auth, db

from .conftest import EMAIL


def test_every_api_route_needs_sign_in(anonymous):
    public = {"/api/health", "/api/options"}
    checked = 0
    for path, methods in anonymous.get("/openapi.json").json()["paths"].items():
        if path in public or path.startswith("/api/auth"):
            continue
        for method in methods:
            url = path.replace("{account_id}", "ACC-2002").replace("{ticket_id}", "1")
            body = {"subject": "a", "body": "b"} if method == "post" else None
            assert anonymous.request(method, url, json=body, params={"ids": "x"}).status_code == 401, (method, path)
            checked += 1
    assert checked >= 8


def test_sign_out_ends_the_session(client):
    token = client.cookies[auth.COOKIE]
    assert client.get("/api/queue").status_code == 200
    client.post("/api/auth/logout")
    client.cookies.set(auth.COOKIE, token)
    assert client.get("/api/queue").status_code == 401


def test_expired_session_is_refused(client):
    with db.connect() as c:
        c.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00'")
    assert client.get("/api/queue").status_code == 401


@pytest.fixture
def google(anonymous, monkeypatch):
    """Sign in through a pretend Google that returns the given identity."""

    def sign_in(change_state=False, **identity):
        start = anonymous.get("/api/auth/login")
        query = {k: v[0] for k, v in parse_qs(urlsplit(start.headers["location"]).query).items()}
        claims = {"sub": "google-1", "email": EMAIL, "email_verified": True, "nonce": query["nonce"], **identity}
        monkeypatch.setattr(auth, "exchange_code", lambda code, verifier, uri: claims)
        state = "forged" if change_state else query["state"]
        done = anonymous.get("/api/auth/callback", params={"code": "abc", "state": state})
        return done.headers["location"], anonymous.get("/api/auth/me").json()["email"]

    return sign_in


def test_sign_in_starts_at_google(anonymous):
    start = anonymous.get("/api/auth/login")
    url = urlsplit(start.headers["location"])
    query = parse_qs(url.query)
    assert (url.scheme, url.netloc) == ("https", "accounts.google.com")
    assert query["redirect_uri"] == ["http://127.0.0.1:8000/api/auth/callback"]
    assert query["code_challenge_method"] == ["S256"]
    assert "test-secret" not in start.headers["location"]


def test_allowed_people_can_sign_in(google):
    assert google() == ("/", EMAIL)
    assert google(sub="google-2", email="Ana@Team.Example") == ("/", "ana@team.example")


@pytest.mark.parametrize(
    "identity, problem",
    [
        ({"email": "eve@gmail.com"}, "not_allowed"),
        ({"email": "jay@example.com.evil.test"}, "not_allowed"),
        ({"email": "eve@notteam.example"}, "not_allowed"),
        ({"email_verified": False}, "not_allowed"),
        ({"nonce": "replayed"}, "failed"),
        ({"change_state": True}, "expired"),
    ],
)
def test_other_sign_ins_are_refused(google, identity, problem):
    assert google(**identity) == (f"/?signin={problem}", None)


def test_callback_without_a_started_sign_in_is_refused(anonymous):
    done = anonymous.get("/api/auth/callback", params={"code": "abc", "state": "x"})
    assert done.headers["location"] == "/?signin=expired"


def test_nobody_is_allowed_when_the_list_is_empty(google, monkeypatch):
    monkeypatch.setenv("ALLOWED_EMAILS", "")
    assert google() == ("/?signin=not_allowed", None)


def test_removing_an_address_signs_the_person_out(client, monkeypatch):
    assert client.get("/api/queue").status_code == 200
    monkeypatch.setenv("ALLOWED_EMAILS", "someone@example.com")
    assert client.get("/api/queue").status_code == 401


def test_missing_settings_are_reported_without_values(anonymous, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "")
    assert anonymous.get("/api/auth/me").json() == {"email": None, "demo": False, "demo_available": False, "missing_settings": ["GOOGLE_CLIENT_SECRET"]}
    assert anonymous.get("/api/auth/login").headers["location"] == "/?signin=not_set_up"


def test_changed_email_keeps_the_same_user(storage):
    auth.start_session("google-1", EMAIL)
    auth.start_session("google-1", "new@team.example")
    with db.connect() as c:
        assert [r["email"] for r in c.execute("SELECT email FROM users")] == ["new@team.example"]


def test_run_limits(client, fake_agent, monkeypatch):
    monkeypatch.setenv("RUNS_PER_MINUTE", "2")
    ticket = {"subject": "slow", "body": "It is slow"}
    codes = [client.post("/api/triage/stream", json=ticket).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
