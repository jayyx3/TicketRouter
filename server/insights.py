"""What the queue can tell us: past corrections, outages and doubtful results."""

from __future__ import annotations

from typing import Any

import numpy as np

from triage_agent.backend.schemas import Team

from . import db

# A ticket approved for a team that no longer exists is not a precedent.
TEAMS = {team.value for team in Team}

# Measured on the 330 dataset tickets with gemini-embedding-001, for pairs about the
# same product. Of the pairs above 0.92, 99% describe the same issue. Above 0.89
# it is about two thirds, which is good enough for examples but not for a decision.
SAME_ISSUE = 0.92
RELATED = 0.89

MAX_EXAMPLES = 3

INCIDENT_WINDOW_MINUTES = 60
INCIDENT_MIN_TICKETS = 4


def reviewed_examples(workspace: str, embedding: list[float] | None) -> list[dict[str, Any]]:
    """The most similar tickets that a person has already checked."""
    packed = db.pack(embedding)
    if packed is None:
        return []
    query = db.unpack(packed)
    scored = [
        (float(query @ vector), row)
        for row in db.rows_with_embeddings(workspace, "reviewed_at IS NOT NULL")
        if (vector := db.unpack(row["embedding"])).shape == query.shape
    ]
    scored = [item for item in scored if item[0] >= RELATED]
    # Similarity first; the newest review wins between equally close tickets.
    scored.sort(key=lambda item: (round(item[0], 2), item[1]["reviewed_at"]), reverse=True)
    return [db.to_ticket(row) for _, row in scored[:MAX_EXAMPLES]]


def find_precedent(
    workspace: str, embedding: list[float] | None, product: str | None
) -> dict[str, Any] | None:
    """The newest reviewed ticket about the same issue with the same product."""
    packed = db.pack(embedding)
    if packed is None:
        return None
    query = db.unpack(packed)
    same = [
        row
        for row in db.rows_with_embeddings(workspace, "reviewed_at IS NOT NULL AND product IS ?", (product,))
        if row["team"] in TEAMS and _similar(query, row)
    ]
    return db.to_ticket(max(same, key=lambda row: row["reviewed_at"])) if same else None


def apply_precedent(ai: dict[str, Any], precedent: dict[str, Any] | None) -> dict[str, Any]:
    """Reuse a person's team and category for the same issue.

    In tests the model kept its own choice even when shown the correction, so
    this is done in code. Urgency stays with the model: impact can differ.
    """
    if precedent is None:
        return ai
    return {
        **ai,
        "recommended_team": precedent["team"],
        "category": precedent["category"],
        "precedent": {
            "ticket_id": precedent["id"],
            "reviewed_by": precedent["reviewed_by"],
            "model_team": ai["recommended_team"],
            "model_category": ai["category"],
        },
    }


def format_examples(tickets: list[dict[str, Any]]) -> str:
    return "\n\n".join(
        f"--- Example {i} ---\n"
        f"Subject: {t['subject']}\n"
        f"Message: {t['body'][:600]}\n"
        f"Category: {t['category']}\nUrgency: {t['urgency']}\nTeam: {t['team']}"
        for i, t in enumerate(tickets, start=1)
    )


def find_incidents(rows: list[Any]) -> list[dict[str, Any]]:
    """Group recent tickets about the same issue; large groups are incidents.

    The same complaint about two products is two issues. A ticket that names no
    product counts towards any product's group, but never links two products.
    """
    rows = sorted(rows, key=lambda row: row["created_at"], reverse=True)
    unnamed = [row for row in rows if not row["product"]]
    incidents = []
    for product in dict.fromkeys(row["product"] for row in rows if row["product"]):
        named = [row for row in rows if row["product"] == product]
        incidents += _group(named, extra=unnamed)

    counted = {i for incident in incidents for i in incident["ticket_ids"]}
    incidents += _group([row for row in unnamed if row["id"] not in counted])
    return incidents


def _group(rows: list[Any], extra: list[Any] = ()) -> list[dict[str, Any]]:
    incidents = []
    while rows:
        lead = db.unpack(rows[0]["embedding"])
        same = [row for row in rows if _similar(lead, row)]
        rows = [row for row in rows[1:] if row not in same]
        same += [row for row in extra if _similar(lead, row)]
        if len(same) >= INCIDENT_MIN_TICKETS:
            newest = max(same, key=lambda row: row["created_at"])
            incidents.append(
                {
                    "subject": newest["subject"],
                    "product": next((row["product"] for row in same if row["product"]), None),
                    "ticket_ids": sorted(row["id"] for row in same),
                    "first_at": min(row["created_at"] for row in same),
                    "window_minutes": INCIDENT_WINDOW_MINUTES,
                }
            )
    return incidents


def _similar(lead: np.ndarray, row: Any) -> bool:
    other = db.unpack(row["embedding"])
    return other.shape == lead.shape and float(lead @ other) >= SAME_ISSUE


def current_incidents(workspace: str) -> list[dict[str, Any]]:
    return find_incidents(db.recent_rows(workspace, INCIDENT_WINDOW_MINUTES))


def review_flags(ai: dict[str, Any], evidence_sufficient: bool, body: str) -> list[str]:
    """Plain reasons why a person should look closely at this result."""
    flags = []
    if ai["urgency"] == "P1":
        flags.append("Critical urgency")
    if not evidence_sufficient:
        flags.append("Little supporting evidence")
    if len(body.split()) < 8:
        flags.append("Very short message")
    if ai["recommended_team"] == "General Support":
        flags.append("No clear team")
    return flags
