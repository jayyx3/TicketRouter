import json

from server import db, insights

from .conftest import make_result

TICKET = {"subject": "Exports slow", "body": "Exports have been slow for everyone since this morning"}
FIX = {"category": "Bug", "urgency": "P2", "team": "Integrations", "reply": "Fixed reply"}


def triage(client, **changes):
    text = client.post("/api/triage/stream", json={**TICKET, **changes}).text
    block = next(b for b in text.split("\n\n") if b.startswith("event: result"))
    return json.loads(block.split("data: ", 1)[1])["data"]


def test_triaged_ticket_is_saved(client, fake_agent):
    saved = triage(client)["ticket"]
    [listed] = client.get("/api/queue").json()["tickets"]
    assert listed == saved
    assert (saved["team"], saved["status"], saved["created_by"]) == ("SalesLens Support", "to_review", "jay@example.com")


def test_approving_without_changes_is_not_a_correction(client, fake_agent):
    ticket = triage(client)["ticket"]
    same = {k: ticket[k] for k in ("category", "urgency", "team")}
    reviewed = client.post(f"/api/queue/{ticket['id']}/review", json={**same, "reply": "New words"}).json()
    assert (reviewed["status"], reviewed["corrected"], reviewed["reply"]) == ("approved", False, "New words")


def test_corrections_reach_the_next_similar_ticket_only(client, fake_agent):
    ticket = triage(client)["ticket"]
    reviewed = client.post(f"/api/queue/{ticket['id']}/review", json=FIX).json()
    assert reviewed["corrected"] and reviewed["ai"]["recommended_team"] == "SalesLens Support"

    assert triage(client)["examples_used"] == 1
    assert "Team: Integrations" in fake_agent[-1]
    assert triage(client, subject="Invoice question")["examples_used"] == 0
    assert fake_agent[-1] == ""


def test_same_issue_reuses_the_newest_human_decision(client, fake_agent, monkeypatch):
    monkeypatch.setenv("RUNS_PER_MINUTE", "10")
    first = triage(client, product="SalesLens")["ticket"]
    client.post(f"/api/queue/{first['id']}/review", json=FIX)
    second = triage(client, product="SalesLens")["ticket"]
    # Team and category follow the person; urgency stays with the model.
    assert (second["team"], second["category"], second["urgency"]) == ("Integrations", "Bug", "P3")
    assert second["ai"]["precedent"] == {
        "ticket_id": first["id"], "reviewed_by": "jay@example.com",
        "model_team": "SalesLens Support", "model_category": "Performance",
    }

    newer = client.post(f"/api/queue/{second['id']}/review", json={**FIX, "team": "Billing"}).json()
    assert newer["corrected"]
    assert triage(client, product="SalesLens")["ticket"]["team"] == "Billing"

    # Another product, or another issue, is not affected.
    assert triage(client, product="Stockroom")["ticket"]["team"] == "SalesLens Support"
    other = triage(client, product="SalesLens", subject="Invoice question")["ticket"]
    assert other["team"] == "SalesLens Support" and "precedent" not in other["ai"]


def test_unknown_team_is_refused(client, fake_agent):
    ticket = triage(client)["ticket"]
    bad = client.post(f"/api/queue/{ticket['id']}/review", json={**FIX, "team": "Made-up Team"})
    assert bad.status_code == 422


def test_ticket_must_be_approved_before_closing(client, fake_agent):
    url = f"/api/queue/{triage(client)['ticket']['id']}"
    assert client.post(f"{url}/close").status_code == 409
    client.post(f"{url}/review", json=FIX)
    assert client.post(f"{url}/close").json()["status"] == "closed"


def test_agent_failure_saves_nothing(client, fake_agent, monkeypatch):
    from server import app as app_module

    async def broken(ticket, examples):
        raise RuntimeError("model down")
        yield

    monkeypatch.setattr(app_module, "run_agent", broken)
    assert "event: error" in client.post("/api/triage/stream", json=TICKET).text
    assert client.get("/api/queue").json()["tickets"] == []


def add(vector, product="SalesLens", minutes_ago=0):
    from datetime import timedelta

    ticket = db.add_ticket(
        workspace=db.TEAM, username="jay", subject="Slow", body="Slow", product=product, plan_tier=None,
        ai=make_result().model_dump(mode="json"), flags=[], embedding=vector,
    )
    with db.connect() as c:
        at = (db.now() - timedelta(minutes=minutes_ago)).isoformat()
        c.execute("UPDATE tickets SET created_at = ? WHERE id = ?", (at, ticket["id"]))
    return ticket["id"]


def test_incident_needs_enough_recent_similar_tickets(storage):
    ids = [add([1.0, 0.02 * i], minutes_ago=i) for i in range(3)]
    add([0.0, 1.0])                       # a different issue
    add([1.0, 0.0], product="Stockroom")  # the same words about another product
    add([1.0, 0.0], minutes_ago=90)       # too old
    add(None)                             # saved without an embedding
    assert insights.current_incidents(db.TEAM) == []

    ids.append(add([1.0, 0.0], product=None))
    [incident] = insights.current_incidents(db.TEAM)
    assert incident["ticket_ids"] == sorted(ids)


def test_review_flags():
    ai = make_result(urgency="P1", recommended_team="General Support").model_dump(mode="json")
    assert insights.review_flags(ai, False, "Help") == [
        "Critical urgency", "Little supporting evidence", "Very short message", "No clear team",
    ]
    assert insights.review_flags(make_result().model_dump(mode="json"), True, TICKET["body"]) == []
