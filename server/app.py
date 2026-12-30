"""TicketRouter web server: the JSON API under /api and the built React app.

    python -m uvicorn server.app:app --port 8000
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from typing import Any, AsyncIterator, Iterator

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from triage_agent.backend import api as triage_api
from triage_agent.backend.schemas import (
    IssueCategory,
    PlanTier,
    Team,
    TicketInput,
    Urgency,
)
from account_briefs.summary import summarize_account_stream

from . import auth, db, demo, insights, labelling

logger = logging.getLogger("uvicorn.error")

DIST = db.ROOT / "frontend" / "dist"

sse = triage_api.create_sse_message


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    db.init()
    async with triage_api.lifespan(app):
        yield


app = FastAPI(title="TicketRouter", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(demo.router)
app.include_router(labelling.router)
signed_in = Depends(auth.current_user)


def event_stream(events: Any) -> StreamingResponse:
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return await triage_api.health()


@app.get("/api/options")
def options() -> dict[str, list[str]]:
    return {
        "categories": [c.value for c in IssueCategory],
        "urgencies": [u.value for u in Urgency],
        "teams": [t.value for t in Team],
    }


# Triage and queue ------------------------------------------------------------


class NewTicket(BaseModel):
    subject: str = Field(min_length=1, max_length=300)
    body: str = Field(min_length=1, max_length=10_000)
    product: str | None = Field(default=None, max_length=60)
    plan_tier: PlanTier | None = None


class Review(BaseModel):
    category: IssueCategory
    urgency: Urgency
    team: Team
    reply: str = Field(min_length=1, max_length=10_000)


def embed(ticket: NewTicket) -> list[float] | None:
    """Embed like the stored tickets. Without one, triage still works."""
    from triage_agent.backend.retrieval import embeddings

    try:
        text = f"Subject: {ticket.subject}\n\nBody:\n{ticket.body}"
        return embeddings.embed_documents([text])[0]
    except Exception as exc:
        logger.warning("Ticket saved without an embedding: %s", exc)
        return None


def run_agent(ticket: NewTicket, examples: str) -> AsyncIterator[dict]:
    from triage_agent.backend.agent import triage_ticket_stream

    return triage_ticket_stream(TicketInput(**ticket.model_dump()), examples)


@app.post("/api/triage/stream")
async def triage(ticket: NewTicket, user: dict = Depends(auth.spend_run)) -> StreamingResponse:
    workspace = user["workspace"]

    async def events() -> AsyncIterator[str]:
        yield sse("status", {"message": "Ticket received."})
        try:
            await triage_api.wait_for_initialization()
            embedding = await asyncio.to_thread(embed, ticket)
            examples = insights.reviewed_examples(workspace, embedding)
            async for event in run_agent(ticket, insights.format_examples(examples)):
                if event["event"] == "result":
                    ai = insights.apply_precedent(
                        event["data"]["final_result"].model_dump(mode="json"),
                        insights.find_precedent(workspace, embedding, ticket.product),
                    )
                    saved = db.add_ticket(
                        workspace=workspace,
                        username=user["email"],
                        **ticket.model_dump(mode="json"),
                        ai=ai,
                        flags=insights.review_flags(ai, event["data"]["retrieval_sufficient"], ticket.body),
                        embedding=embedding,
                    )
                    yield sse(
                        "result",
                        {
                            "data": {
                                "ticket": saved,
                                "examples_used": len(examples),
                                "incidents": insights.current_incidents(workspace),
                            }
                        },
                    )
                else:
                    yield sse(event["event"], {k: v for k, v in event.items() if k != "event"})
        except Exception as exc:
            logger.exception("Triage failed")
            yield sse("error", {"message": f"Triage failed: {exc}"})

    return event_stream(events())


@app.get("/api/queue")
def queue(user: dict = signed_in) -> dict[str, Any]:
    workspace = user["workspace"]
    return {"tickets": db.list_tickets(workspace), "incidents": insights.current_incidents(workspace)}


@app.post("/api/queue/{ticket_id}/review")
def review(ticket_id: int, body: Review, user: dict = signed_in) -> dict[str, Any]:
    ticket = db.review_ticket(
        user["workspace"], ticket_id, user["email"],
        body.category.value, body.urgency.value, body.team.value, body.reply,
    )
    if ticket is None:
        raise HTTPException(404, "That ticket no longer exists.")
    return ticket


@app.post("/api/queue/{ticket_id}/close")
def close(ticket_id: int, user: dict = signed_in) -> dict[str, Any]:
    ticket = db.close_ticket(user["workspace"], ticket_id)
    if ticket is None:
        raise HTTPException(409, "Approve this ticket before closing it.")
    return ticket


# Dataset: accounts and past tickets ------------------------------------------


@lru_cache
def load_json(name: str) -> list[dict[str, Any]]:
    return json.loads((db.ROOT / "data" / name).read_text(encoding="utf-8"))


class BriefRequest(BaseModel):
    days: int = Field(default=90, ge=1, le=365)
    analysis_date: date | None = None


@app.get("/api/accounts", dependencies=[signed_in])
def list_accounts() -> dict[str, Any]:
    latest = max(ticket["created_at"] for ticket in load_json("tickets.json"))
    return {"accounts": load_json("accounts.json"), "latest_ticket_date": latest[:10]}


@app.get("/api/tickets", dependencies=[signed_in])
def past_tickets(ids: str = Query(max_length=400)) -> list[dict[str, Any]]:
    wanted = set(ids.split(","))
    return [t for t in load_json("tickets.json") if t["ticket_id"] in wanted]


def known_account(account_id: str) -> str:
    if not any(a["account_id"] == account_id for a in load_json("accounts.json")):
        raise HTTPException(404, f"No account with ID {account_id}.")
    return account_id


@app.post("/api/accounts/{account_id}/brief/stream")
def stream_brief(
    request: BriefRequest,
    account_id: str = Depends(known_account),
    user: dict = Depends(auth.spend_run),
) -> StreamingResponse:
    def events() -> Iterator[str]:
        for event in summarize_account_stream(
            account_id=account_id, days=request.days, analysis_date=request.analysis_date
        ):
            payload: dict[str, Any] = {"message": event.message}
            if event.event_type == "result":
                # model_dump_json writes missing scores (NaN) as null; json.dumps
                # would write NaN, which browsers can't parse.
                payload["data"] = json.loads(event.data.model_dump_json())
            yield sse(event.event_type, payload)

    return event_stream(events())


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
