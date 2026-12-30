"""Tests use a temporary database and never call an AI model."""

import os

os.environ["GOOGLE_API_KEY"] = "test-key"
os.environ["GEMINI_LLM_MODEL"] = "test-model"
os.environ["GEMINI_EMBEDDING_MODEL"] = "test-embedding"
# Set here so that a real .env file can't change the tests.
os.environ["RUNS_PER_MINUTE"] = "4"
os.environ["RUNS_PER_DAY"] = "100"
os.environ["GOOGLE_CLIENT_ID"] = "test-client"
os.environ["GOOGLE_CLIENT_SECRET"] = "test-secret"
os.environ["ALLOWED_EMAILS"] = "jay@example.com, @team.example"
os.environ["PUBLIC_URL"] = ""
os.environ["DEMO_RUNS_PER_DAY"] = ""

import pytest
from fastapi.testclient import TestClient

from server import app as app_module
from server import auth, db
from triage_agent.backend.schemas import TriageResult

EMAIL = "jay@example.com"


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv("TICKETROUTER_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("TICKETROUTER_LABELS", str(tmp_path / "labels.json"))
    db.init()


@pytest.fixture
def anonymous():
    # Not used as a context manager, so the real agent never starts.
    return TestClient(app_module.app, base_url="http://127.0.0.1:8000", follow_redirects=False)


@pytest.fixture
def client(anonymous):
    anonymous.cookies.set(auth.COOKIE, auth.start_session("google-1", EMAIL))
    return anonymous


def make_result(**changes):
    return TriageResult(
        **{
            "product_area": "Exports",
            "category": "Performance",
            "urgency": "P3",
            "reasoning": "Exports are slow.",
            "known_issue": False,
            "recommended_team": "SalesLens Support",
            "draft_response": "We're looking into it.",
            **changes,
        }
    )


@pytest.fixture
def fake_agent(monkeypatch):
    """Replace the agent and embeddings. Returns the examples each run received."""
    received = []

    async def ready():
        pass

    async def run(ticket, examples):
        received.append(examples)
        yield {"event": "progress", "node": "retrieve", "message": "Searching"}
        yield {"event": "result", "data": {"final_result": make_result(), "retrieval_sufficient": True}}

    monkeypatch.setattr(app_module.triage_api, "wait_for_initialization", ready)
    monkeypatch.setattr(app_module, "run_agent", run)
    monkeypatch.setattr(app_module, "embed", lambda ticket: [1.0, 0.0] if "slow" in ticket.subject else [0.0, 1.0])
    return received
