import json
import subprocess
import sys

from server import db, labelling

LABEL = {"category": "Billing", "urgency": "P4", "team": "Billing"}


def test_sample_is_stable_and_hides_the_dataset_labels(client):
    data = client.get("/api/labelling").json()
    assert len(data["tickets"]) == 100
    assert len({t["subject"] for t in data["tickets"]}) == 100
    assert set(data["tickets"][0]) == {"ticket_id", "subject", "body", "product"}
    labelling.sample.cache_clear()
    assert [t["ticket_id"] for t in labelling.sample()] == [t["ticket_id"] for t in data["tickets"]]


def test_labels_are_saved_to_the_file(client):
    ticket_id = labelling.sample()[0]["ticket_id"]
    assert client.put(f"/api/labelling/{ticket_id}", json=LABEL).status_code == 200
    assert json.loads(labelling.labels_path().read_text()) == {ticket_id: LABEL}
    assert client.put("/api/labelling/TKT-0", json=LABEL).status_code == 404


def test_ai_labels_are_hidden_until_a_person_saves_one(client):
    ticket_id = labelling.sample()[0]["ticket_id"]
    labelling.labels_path().write_text(json.dumps({ticket_id: {**LABEL, "labelled_by": "AI"}}))
    assert client.get("/api/labelling").json()["labels"] == {}
    client.put(f"/api/labelling/{ticket_id}", json=LABEL)
    assert client.get("/api/labelling").json()["labels"] == {ticket_id: LABEL}


def test_database_setup_finds_its_files_from_any_folder(tmp_path):
    code = (
        f"import sys; sys.path.insert(0, {str(db.ROOT)!r})\n"
        "from triage_agent import setup_db as s\n"
        "print('counts', len(s.load_tickets()), len(s.load_knowledge_base()))"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True)
    assert "counts 330 59" in done.stdout, done.stderr
