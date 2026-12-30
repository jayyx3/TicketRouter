import sqlite3
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from server import app as app_module
from server import auth, db, demo

from .test_queue import FIX, TICKET, triage


def visitor():
    client = TestClient(app_module.app, base_url="http://127.0.0.1:8000")
    assert client.post("/api/auth/demo").status_code == 200
    return client


@pytest.fixture(autouse=True)
def demo_on(monkeypatch):
    monkeypatch.setenv("DEMO_RUNS_PER_DAY", "6")


def subjects(client):
    return [t["subject"] for t in client.get("/api/queue").json()["tickets"]]


def test_demo_is_off_unless_it_is_configured(anonymous, monkeypatch):
    guest = visitor()
    monkeypatch.setenv("DEMO_RUNS_PER_DAY", "")
    assert anonymous.post("/api/auth/demo").status_code == 404
    assert anonymous.get("/api/auth/me").json()["demo_available"] is False
    assert guest.get("/api/queue").status_code == 401  # and running demos end


def test_workspaces_are_separate(client, fake_agent):
    ours = triage(client)["ticket"]
    client.post(f"/api/queue/{ours['id']}/review", json=FIX)
    one, two = visitor(), visitor()
    assert len(subjects(one)) == len(demo.SAMPLES)

    theirs = triage(one)
    assert theirs["examples_used"] == 0  # our correction is not visible to a visitor
    assert TICKET["subject"] in subjects(one)
    assert TICKET["subject"] not in subjects(two)
    assert subjects(client) == [TICKET["subject"]]

    for other, ticket in ((one, ours), (two, theirs["ticket"]), (client, theirs["ticket"])):
        assert other.post(f"/api/queue/{ticket['id']}/review", json=FIX).status_code == 404
        assert other.post(f"/api/queue/{ticket['id']}/close").status_code == 409


def test_visitors_cannot_label(client):
    guest = visitor()
    assert guest.get("/api/labelling").status_code == 403
    label = {"category": "Billing", "urgency": "P4", "team": "Billing"}
    assert guest.put("/api/labelling/TKT-30011", json=label).status_code == 403


def test_demo_limits(fake_agent, monkeypatch):
    monkeypatch.setattr(auth, "DEMO_RUNS_PER_MINUTE", 100)
    monkeypatch.setenv("RUNS_PER_MINUTE", "100")
    one, two = visitor(), visitor()

    def runs(guest, times):
        return [guest.post("/api/triage/stream", json=TICKET).status_code for _ in range(times)]

    assert runs(one, 6) == [200] * 5 + [429]  # five for each visitor
    assert runs(two, 2) == [200, 429]  # six a day for everyone


def test_old_visitors_are_deleted_with_their_tickets(client, fake_agent):
    triage(client)
    visitor()
    with db.connect() as c:
        past = (db.now() - timedelta(minutes=1)).isoformat()
        c.execute("UPDATE sessions SET expires_at = ? WHERE user_id != 1", (past,))
    demo.delete_old_visitors()
    with db.connect() as c:
        assert [r["email"] for r in c.execute("SELECT email FROM users")] == ["jay@example.com"]
        assert [r["workspace"] for r in c.execute("SELECT workspace FROM tickets")] == [db.TEAM]


def test_a_database_from_before_the_demo_is_upgraded(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    old_schema = db.SCHEMA.replace(",\n    workspace TEXT NOT NULL DEFAULT 'team'", "")
    assert old_schema != db.SCHEMA
    with sqlite3.connect(path) as c:
        c.executescript(old_schema)
        c.execute(
            """INSERT INTO tickets (created_at, created_by, subject, body, ai, flags, category, urgency, team, reply)
               VALUES ('2026-01-01', 'a', 'Old', 'b', '{}', '[]', 'Bug', 'P3', 'Billing', 'r')"""
        )
    monkeypatch.setenv("TICKETROUTER_DB", str(path))
    db.init()
    db.init()
    assert [t["subject"] for t in db.list_tickets(db.TEAM)] == ["Old"]
