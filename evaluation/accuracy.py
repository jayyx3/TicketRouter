"""Measure triage accuracy against the labels in data/labels.json.

    python -m evaluation.accuracy

Runs every ticket in data/labels.json through the agent twice, with and without
search, and writes reports/accuracy.md. Answers are cached in var/, so a run
that stops early continues where it left off.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import os
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from langchain_core.rate_limiters import InMemoryRateLimiter

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("category", "urgency", "team")
VARIANTS = {"with_search": "Full agent", "without_search": "Same model, no search"}
MAX_ATTEMPTS = 6
REQUESTS_PER_MINUTE = 13

Labels = dict[str, dict[str, str]]


# Scoring ---------------------------------------------------------------------


def wilson(correct: int, total: int) -> tuple[float, float]:
    """95% confidence interval for a proportion."""
    if total == 0:
        return 0.0, 0.0
    z = 1.96
    p = correct / total
    centre = p + z * z / (2 * total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return max(0.0, (centre - spread) / scale), min(1.0, (centre + spread) / scale)


def macro_f1(truth: list[str], answers: list[str]) -> float:
    """F1 averaged over the classes a person used, so rare ones count equally."""
    scores = []
    for name in set(truth):
        hits = sum(t == a == name for t, a in zip(truth, answers))
        scores.append(2 * hits / (truth.count(name) + answers.count(name)))
    return sum(scores) / len(scores)


def sign_test(wins: int, losses: int) -> float:
    """Exact two-sided p-value that a difference this large is chance (McNemar)."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n
    return min(1.0, 2 * tail)


def score(labels: Labels, answers: Labels, field: str) -> dict[str, Any]:
    ids = sorted(labels)
    truth = [labels[i][field] for i in ids]
    given = [answers[i][field] for i in ids]
    correct = sum(t == g for t, g in zip(truth, given))
    low, high = wilson(correct, len(ids))
    result = {
        "correct": correct,
        "accuracy": correct / len(ids),
        "low": low,
        "high": high,
        "macro_f1": macro_f1(truth, given),
    }
    if field == "urgency":
        close = sum(abs(int(t[1]) - int(g[1])) <= 1 for t, g in zip(truth, given))
        result["within_one_level"] = close / len(ids)
    return result


def compare(labels: Labels, a: Labels, b: Labels, field: str) -> dict[str, Any]:
    right = [(a[i][field] == labels[i][field], b[i][field] == labels[i][field]) for i in labels]
    wins = sum(x and not y for x, y in right)
    losses = sum(y and not x for x, y in right)
    return {"only_a_correct": wins, "only_b_correct": losses, "p_value": sign_test(wins, losses)}


def p_text(p: float) -> str:
    return "below 0.01" if p < 0.01 else f"{p:.2f}"


def label_source(labels: Labels) -> str:
    """Say who made the labels, because it decides how far to trust the numbers."""
    drafted = Counter(label["labelled_by"] for label in labels.values() if "labelled_by" in label)
    if not drafted:
        return "A person made all the labels."
    parts = [f"{count} labels were assigned by {name}" for name, count in drafted.items()]
    by_person = len(labels) - sum(drafted.values())
    return f"{' and '.join(parts)}, and a person made or confirmed {by_person}."


def build_report(labels: Labels, answers: dict[str, Labels], dataset: Labels, model: str) -> tuple[dict, str]:
    total = len(labels)
    most_common = {f: Counter(label[f] for label in labels.values()).most_common(1)[0][0] for f in FIELDS}
    baseline = {i: most_common for i in labels}
    rows: list[tuple[str, Labels, tuple[str, ...]]] = [
        *((name, answers[key], FIELDS) for key, name in VARIANTS.items()),
        ("Always the most common answer", baseline, FIELDS),
        ("The dataset's own labels", dataset, FIELDS),
    ]
    scores = {name: {f: score(labels, given, f) for f in fields} for name, given, fields in rows}
    effect = {f: compare(labels, answers["with_search"], answers["without_search"], f) for f in FIELDS}

    def cell(name: str, field: str) -> str:
        s = scores[name].get(field)
        return f"{s['accuracy']:.0%} ({s['low']:.0%} to {s['high']:.0%})" if s else "No label"

    lines = [
        "# Triage accuracy",
        "",
        f"Measured on {total} labelled tickets, using `{model}`.",
        label_source(labels),
        "Brackets show the 95% confidence interval.",
        "",
    ]
    if total < 50:
        lines += [f"**Only {total} tickets are labelled, so these numbers are rough.**", ""]
    lines += ["| | Category | Urgency | Team |", "|---|---|---|---|"]
    lines += [f"| {name} | " + " | ".join(cell(name, f) for f in FIELDS) + " |" for name in scores]
    full = scores[VARIANTS["with_search"]]
    lines += [
        "",
        f"The full agent's urgency is within one level {full['urgency']['within_one_level']:.0%} of the time. "
        f"Its macro F1 is {full['category']['macro_f1']:.2f} for category and {full['team']['macro_f1']:.2f} for team.",
        "",
        "## Does search help?",
        "",
        "| | Only right with search | Only right without search | p-value |",
        "|---|---:|---:|---:|",
        *(
            f"| {f.capitalize()} | {e['only_a_correct']} | {e['only_b_correct']} | {p_text(e['p_value'])} |"
            for f, e in effect.items()
        ),
        "",
        "A p-value above 0.05 means the difference could easily be chance.",
        "",
        "## Limits",
        "",
        "- The labels are one reader's judgement. Another reader may disagree on some tickets.",
        "- The tickets are synthetic. Real tickets will differ.",
        "- Each ticket has four past tickets about the same situation, so search can find a close match and its labels. "
        "The full agent's row therefore shows recurring problems. For a new kind of problem, the row without search is a better guide.",
        *(
            ["- The AI that assigned labels also wrote the situations behind the tickets, so its labels are not independent. "
             "Labels from a person who has not seen the project would be a harder test."]
            if any("labelled_by" in label for label in labels.values())
            else []
        ),
        "",
    ]
    data = {"tickets": total, "model": model, "scores": scores, "search_effect": effect}
    return data, "\n".join(lines)


# Running the agent -----------------------------------------------------------


def with_retries(call: Callable[[], Any]) -> Any:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return call()
        except Exception as exc:
            temporary = any(code in str(exc) for code in ("429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE"))
            if not temporary or attempt == MAX_ATTEMPTS:
                raise
            print(f"  Gemini is busy or limited; waiting {20 * attempt}s", file=sys.stderr, flush=True)
            time.sleep(20 * attempt)


def ask(variant: str, ticket: dict[str, Any]) -> dict[str, str]:
    from triage_agent.backend import agent, retrieval
    from triage_agent.backend.schemas import TicketInput

    retrieval.STRICT = True  # A silent fallback would distort the comparison.
    # The ID keeps the ticket from being found as evidence for itself.
    given = {k: ticket[k] for k in ("ticket_id", "subject", "body", "product")}
    state = {"ticket": TicketInput(**given)}
    run = agent.triage_agent.invoke if variant == "with_search" else agent.final_reasoning
    result = run(state)["final_result"].model_dump(mode="json")
    return {"category": result["category"], "urgency": result["urgency"], "team": result["recommended_team"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--labels", type=Path, default=ROOT / "data" / "labels.json")
    parser.add_argument("--output", type=Path, default=ROOT / "reports")
    parser.add_argument("--cache", type=Path, default=ROOT / "var" / "accuracy_cache.json")
    parser.add_argument("--workers", type=int, default=3, help="tickets to run at the same time")
    args = parser.parse_args()

    if not args.labels.exists():
        raise SystemExit("No labels yet. Open the app, go to Label tickets, and label some first.")
    labels: Labels = json.loads(args.labels.read_text(encoding="utf-8"))
    tickets = {t["ticket_id"]: t for t in json.loads((ROOT / "data" / "tickets.json").read_text(encoding="utf-8"))}

    from triage_agent.backend.prompts import prompt_final_triage, prompt_retrieval_assessment

    load_dotenv()
    model = os.environ["GEMINI_LLM_MODEL"]
    prompts = prompt_final_triage.FINAL_TRIAGE_PROMPT + prompt_retrieval_assessment.RETRIEVAL_ASSESSMENT_PROMPT
    version = hashlib.sha256(prompts.encode()).hexdigest()[:10]
    cache = json.loads(args.cache.read_text(encoding="utf-8")) if args.cache.exists() else {}

    from triage_agent.backend import agent

    # All workers share one pace, just below the free tier's 15 requests a minute.
    agent.llm.rate_limiter = InMemoryRateLimiter(requests_per_second=REQUESTS_PER_MINUTE / 60, max_bucket_size=1)

    answers: dict[str, Labels] = {v: {} for v in VARIANTS}
    screen, lock = sys.stdout, threading.Lock()

    def answer(ticket_id: str) -> None:
        for variant in VARIANTS:
            key = f"{model}|{version}|{variant}|{ticket_id}"
            if key not in cache:
                result = with_retries(lambda: ask(variant, tickets[ticket_id]))
                with lock:
                    cache[key] = result
                    args.cache.parent.mkdir(parents=True, exist_ok=True)
                    args.cache.write_text(json.dumps(cache, indent=1), encoding="utf-8")
            answers[variant][ticket_id] = cache[key]
        with lock:
            print(f"{len(answers['without_search'])}/{len(labels)} {ticket_id}", file=screen, flush=True)

    # The agent prints its steps, which would bury the progress lines.
    with contextlib.redirect_stdout(io.StringIO()), ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(answer, sorted(labels)))

    dataset = {i: {f: tickets[i][f] for f in FIELDS} for i in labels}
    data, markdown = build_report(labels, answers, dataset, model)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "accuracy.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    (args.output / "accuracy.md").write_text(markdown, encoding="utf-8")
    print("\n" + markdown)


if __name__ == "__main__":
    main()
