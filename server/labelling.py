"""Labelled test tickets, saved to data/labels.json.

The dataset's own labels say what each ticket was meant to be. Accuracy is
measured against what a reader sees in it. A label saved on the page is a
person's; labels drafted by an AI carry a labelled_by field until then. The page never shows the dataset's or the AI's answer.
"""

from __future__ import annotations

import json
import os
import random
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from triage_agent.backend.schemas import IssueCategory, Team, Urgency

from . import db
from .auth import team_member

SAMPLE_SIZE = 100
SEED = 7

router = APIRouter(prefix="/api/labelling", dependencies=[Depends(team_member)])
_lock = threading.Lock()


class Label(BaseModel):
    category: IssueCategory
    urgency: Urgency
    team: Team


def labels_path() -> Path:
    return Path(os.getenv("TICKETROUTER_LABELS") or db.ROOT / "data" / "labels.json")


def read_labels() -> dict[str, dict[str, str]]:
    path = labels_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


@lru_cache
def sample() -> list[dict[str, Any]]:
    """100 tickets with different subjects. The same ones every time."""
    tickets = json.loads((db.ROOT / "data" / "tickets.json").read_text(encoding="utf-8"))
    by_subject = {t["subject"]: t for t in reversed(tickets)}
    ordered = sorted(by_subject.values(), key=lambda t: t["ticket_id"])
    return random.Random(SEED).sample(ordered, SAMPLE_SIZE)


@router.get("")
def get_labelling() -> dict[str, Any]:
    fields = ("ticket_id", "subject", "body", "product")
    # Labels drafted by an AI stay hidden, so a person decides without a hint.
    by_people = {i: label for i, label in read_labels().items() if "labelled_by" not in label}
    return {"tickets": [{f: t[f] for f in fields} for t in sample()], "labels": by_people}


@router.put("/{ticket_id}")
def save_label(ticket_id: str, label: Label) -> dict[str, str]:
    if ticket_id not in {t["ticket_id"] for t in sample()}:
        raise HTTPException(404, f"{ticket_id} isn't one of the tickets to label.")
    with _lock:
        labels = read_labels()
        labels[ticket_id] = label.model_dump(mode="json")
        path = labels_path()
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(labels, indent=2, sort_keys=True), encoding="utf-8")
        temporary.replace(path)
    return labels[ticket_id]
