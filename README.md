# TicketRouter

[![Tests](https://github.com/jayyx3/TicketRouter/actions/workflows/tests.yml/badge.svg)](https://github.com/jayyx3/TicketRouter/actions/workflows/tests.yml)

TicketRouter reads a customer support ticket, decides how urgent it is, picks the team that should handle it and drafts a reply. A person reviews every result before it is closed.

It combines a LangGraph agent, hybrid search and Google Gemini with a FastAPI server and a React interface.

**[Try the live demo](https://ticketrouter-qn41.onrender.com)**. No account is needed. The free server sleeps when nobody uses it, so the first visit can take about a minute.

![The queue: a triaged ticket with its team, urgency, category and draft reply](images/queue.png)

## Features

- **Ticket triage.** The agent sets a category and an urgency from P1 to P4, picks one of ten teams and drafts a reply. It lists the past tickets and the help article it used.
- **Human review.** Every result goes into a queue, where a person corrects, approves and closes it. Doubtful results are flagged.
- **Learning from corrections.** When the same issue comes back for the same product, the team and category a person chose are used again.
- **Outage alerts.** Four or more similar tickets about one product within an hour raise an alert.
- **Account briefs.** Account data and recent tickets become a short brief with risks and talking points for an account manager.
- **Access control.** People sign in with Google. Only approved addresses get in, and each person has a limit on AI runs.
- **Public demo.** Visitors can try the app without an account, in a private workspace with sample tickets. Set `DEMO_RUNS_PER_DAY` to turn it on.

| Live view of the agent's steps | Account brief |
| --- | --- |
| ![Triage in progress: each glass pane is a step the agent takes](images/triage.png) | ![An account brief with a summary, open risks and talking points](images/brief.png) |

## Results

Accuracy on 100 test tickets, with 95% confidence intervals:

| | Category | Urgency | Team |
| --- | --- | --- | --- |
| Full agent, with search | 97% (92 to 99) | 96% (90 to 98) | 94% (88 to 97) |
| Same model, without search | 90% (83 to 94) | 62% (52 to 71) | 96% (90 to 98) |
| Always the most common answer | 34% (25 to 44) | 49% (39 to 59) | 17% (11 to 26) |

Search makes the biggest difference for urgency. Alone, the model tends to rate tickets as more urgent than they are. Search did not improve the choice of team.

**How to read these numbers.** Each test ticket has four past tickets about the same problem in the search database. The first row therefore shows how the agent handles problems that come back. For a new kind of problem, the second row is a better guide. An AI model (Claude) assigned the reference labels, and no person has checked them yet. The [accuracy report](reports/accuracy.md) lists all limits.

The agent and the account briefs also pass all [12 evaluation cases](reports/eval_report.md), which include vague tickets, missing information and conflicting records. Gemini grades part of these cases itself.

## How it works

```mermaid
flowchart LR
    T[New ticket] --> P[Prepare the text]
    P --> S[Search past tickets and help articles]
    S --> E{Enough evidence?}
    E -- "No, up to 3 searches" --> R[Rewrite the query]
    R --> S
    E -- Yes --> G[Gemini writes a structured result]
    G --> H[Apply earlier human decisions]
    H --> Q[(Review queue)]
    Q --> A[A person corrects and approves]
    A -. reused for the same issue .-> H
```

**Search.** Vector search (ChromaDB) finds tickets with a similar meaning. Keyword search (BM25) finds exact terms such as error codes. FlashRank then sorts the combined results. The live demo skips FlashRank (`RERANK=off`), because its free server has too little processor power. The accuracy results above include it.

**Structured output.** Gemini has to fill in a fixed Pydantic schema, so a ticket can never go to a team that doesn't exist.

**Corrections are applied in code.** In tests, the model kept its own choice even when the prompt showed it a person's correction. The server therefore reuses the person's team and category itself. It only does this when two tickets score at least 0.92 in similarity. I measured that limit on the 330 dataset tickets: 99% of same-product pairs above it describe the same issue.

**Account briefs.** Python calculates every number. The model only explains them, in three steps: analysis, risks and the final brief.

[Design notes](docs/design-notes.md) cover failure modes, speed, data privacy and scaling.

## Tech stack

| Part | Tools |
| --- | --- |
| Agent | LangGraph, LangChain, Google Gemini |
| Search | ChromaDB, BM25, FlashRank |
| Server | Python 3.13, FastAPI, Pydantic, SQLite, server-sent events |
| Interface | React, TypeScript, Tailwind CSS, Vite |
| Sign-in | Google OAuth 2.0 with PKCE |
| Quality | pytest, Ruff, GitHub Actions, Docker |

## Quick start with Docker

You need Docker, a Gemini API key from [Google AI Studio](https://aistudio.google.com/) and a Google sign-in client (next section).

```bash
git clone https://github.com/jayyx3/TicketRouter.git
cd TicketRouter
cp .env.example .env    # then fill in the values
docker compose up --build
```

Open http://127.0.0.1:8000. Tickets and reviews are kept in a Docker volume.

### Google sign-in

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project and set up the OAuth consent screen. While the app is in testing, add yourself as a test user.
2. Create an OAuth client of type **Web application**.
3. Under **Authorized redirect URIs**, add `http://127.0.0.1:8000/api/auth/callback` and `http://localhost:8000/api/auth/callback`.
4. Put the client ID and secret in `.env`. List the addresses that may sign in under `ALLOWED_EMAILS`.

## Run without Docker

You need Python 3.13, [uv](https://docs.astral.sh/uv/) and Node.js 22 or newer.

```bash
uv sync
cd frontend && npm install && npm run build && cd ..
uv run python -m uvicorn server.app:app --port 8000
```

The search database is included in `chroma_db`. Rebuild it after changing the tickets or help articles:

```bash
uv run python -m triage_agent.setup_db
```

To work on the interface, keep the server running and start `npm run dev` in `frontend`.

## Deploy on Render

`render.yaml` describes the service, and the app fits in the free plan's 512 MB of memory.

1. In Render, choose **New**, then **Blueprint**, and select this repository.
2. Enter the secrets Render asks for. Set `PUBLIC_URL` to the address of the service, such as `https://ticketrouter.onrender.com`.
3. In the Google Cloud console, add that address followed by `/api/auth/callback` as a redirect URI.

Render's free plan has no permanent disk, so saved tickets are lost when the service restarts. It also sleeps when nobody uses it, which makes the next visit slow.

## Tests and evaluation

```bash
uv run pytest           # unit tests, no AI calls
uv run ruff check .

# 12 evaluation cases: start the triage API first, then run them in a second terminal
uv run python -m uvicorn triage_agent.backend.api:app --port 8000
uv run python -m evaluation.run_evals

uv run python -m evaluation.accuracy    # accuracy on the labelled tickets
```

On every push, GitHub Actions runs the linter and unit tests, builds the web app, and starts the Docker image. The AI evaluation is started by hand from the **Actions** tab, because it uses the Gemini quota.

## Project layout

| Folder | Contents |
| --- | --- |
| `server` | Web server: sign-in, demo, limits, queue, review, alerts, labelling |
| `frontend` | React interface |
| `triage_agent` | The triage agent and its search |
| `account_briefs` | Account briefs |
| `evaluation` | Evaluation cases and the accuracy script |
| `data`, `knowledge-base` | Tickets, accounts and help articles |
| `reports` | Latest evaluation and accuracy results |
| `tests` | Unit tests |

## Data and limits

- The tickets, accounts and help articles describe a fictional company. Gemini wrote the ticket text from 66 prepared situations. [The data guide](data/README.md) explains how.
- Real tickets are messier, so expect lower accuracy on them.
- SQLite and a local vector database suit one server and a small team.
- Gemini's free tier allows 15 requests a minute. A triage takes from a few seconds to about a minute.

## Author and license

Made by [Jay Joshi](https://github.com/jayyx3). Released under the [MIT license](LICENSE).
