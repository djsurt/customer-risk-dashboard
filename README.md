# Customer Risk Dashboard

A dashboard that helps a **Forward-Deployed Engineer (FDE)** stay on top of customer health. It ingests customer signals from a Slack-style support channel, turns messy chat into structured insight, and surfaces — for every customer — **how risky they are, why, and what to do next**.

> Built for the Nixo take-home (Option I). Full data flow: **raw events → enrichment → grouping/dedup → risk scoring → UI**, with new events reflected in the dashboard in ~1s.

![flow](https://img.shields.io/badge/flow-events%20%E2%86%92%20enrich%20%E2%86%92%20dedup%20%E2%86%92%20score%20%E2%86%92%20UI-0f172a)

---

## Quickstart

**Prereqs:** [`uv`](https://docs.astral.sh/uv/) (manages Python 3.12 automatically) and Node 18+.

```bash
# 1. Install backend (uv venv, Python 3.12) + frontend deps
make install

# 2. (optional) Add your Claude API key for LLM-powered enrichment + narratives
cp .env.example backend/.env       # then edit backend/.env: ANTHROPIC_API_KEY=sk-ant-...
#    No key? Skip this — the app runs fully on a deterministic offline fallback.

# 3. Seed the demo dataset (6 customers) and run the pipeline
make seed

# 4. Run backend (:8000) + frontend (:5173) together
make dev
```

Open **http://localhost:5173**.

> First run downloads a small (~90 MB) local embedding model used for de-duplication. After that it's offline.

Prefer two terminals? `make backend` and `make frontend`.

---

## Trigger the live demo

The dashboard updates in real time (Server-Sent Events). To see it move:

- **In the UI:** click **"Inject live events"** and choose a preset (e.g. *Stark outage (LOW → HIGH)* or *Wayne: stale onboarding*) — watch the customer's risk update within ~1s. Reviewers can also use the **Custom event** form to pick any seeded customer and type their own message.
- **From the CLI:**
  ```bash
  cd backend
  uv run python simulate.py list                       # show scenarios
  uv run python simulate.py escalate-stark --stagger 2 # inject 3 escalating outage messages, 2s apart
  uv run python simulate.py wayne-stale-onboarding     # create a stale onboarding account
  uv run python simulate.py message acme "Login is down again, urgent."   # custom message
  ```

> Demo timestamps are **relative** (`days_ago` / `hours_ago`) and resolved to absolute times at run time, so the Wayne stale-onboarding account always lands 18 days stale no matter when you run it.

The four test-procedure cases are baked into the seed data:

| Customer | Lands at | Demonstrates |
|---|---|---|
| **Acme Corp** | 🔴 High | repeated login complaints → **grouped into one issue (×4)** |
| **Globex** | 🔴 High | failed payment + unresolved billing |
| **Initech** | 🟡 Medium | **low engagement** (silent 18 days) + stalled onboarding |
| **Hooli** | 🟡 Medium | unresolved feature blocker (raised ×2) |
| **Umbrella Co** | 🟢 Low | **casual/praise chatter → not flagged** |
| **Stark Industries** | 🟢 Low → 🔴 High | healthy until the live outage scenario flips it |
| **Wayne Analytics** | new → 🟡 Medium | live stale-onboarding scenario demonstrates low engagement |

---

## Using the dashboard

- **Stat cards double as filters** — click *High / Medium / Low* to filter the book; each card shows a share-of-book bar.
- **Search** any account by name, plan, segment, signal, explanation, or recommended next action.
- **Sort** by risk (default), most recent activity, open-issue count, or name.
- **Light / dark theme** toggle in the header — your choice is remembered (defaults to your OS setting).
- **Customer detail** breaks down the exact risk-score signal points, the grouped/de-duplicated issues, and a grounded "Recommended next step."

---

## How the data source works (mocked Slack)

The "source" is a customer **support channel**. Events follow the Slack message shape
(`channel/user/ts/text/thread_ts`), so swapping the simulator for a real Slack Events API
webhook is a drop-in (`POST /api/events` already speaks that shape). Two ways events enter:

- **Seed** (`backend/seed/customers.json`): a baseline conversation per customer, loaded by `make seed`.
- **Simulator**: the UI buttons and `simulate.py` post fresh events to `POST /api/events`.

Bot/"system" posts (e.g. *"Payment failed: invoice #4021 declined"*) flow through the same pipe as a `kind: "system"` event.

---

## Environment variables (`backend/.env`)

| Var | Default | Notes |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Enables Claude enrichment + synthesis. Absent → deterministic offline fallback. |
| `USE_LLM` | `1` | Set `0` to force the offline path even with a key. |
| `ENRICH_MODEL` | `claude-haiku-4-5` | Per-event classification (cheap/fast). |
| `SYNTH_MODEL` | `claude-sonnet-4-6` | Per-customer narrative. |
| `DEDUP_THRESHOLD` | `0.78` | Cosine similarity to merge messages into one issue. |

Check which mode you're in: `curl localhost:8000/api/health`.

---

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/customers` | Dashboard list (risk, explanation, top signal, next action), sorted by risk |
| `GET /api/customers/{id}` | Detail: signal breakdown, grouped issues, timeline |
| `POST /api/events` | Ingest Slack-shaped events |
| `POST /api/simulate/{scenario}` | Run a named demo scenario |
| `GET /api/stream` | Server-Sent Events (realtime updates) |

---

## Project layout

```
backend/                 FastAPI + SQLite (SQLModel)
  app/pipeline/          enrich → group → risk → synthesize → run (orchestration)
  app/routers/           customers · events · simulate · stream(SSE)
  seed/                  demo dataset + loader
  simulate.py            live-event CLI
  tests/                 pytest — 32 tests (risk bands & signals, dedup, enrichment)
web/                     React + Vite + TS + Tailwind, TanStack Query
ARCHITECTURE.md          design write-up (risk model, dedup, tradeoffs, AI usage)
docs/                    demo script + AI-workflow example
```

Run the tests: `make test`.

See **[ARCHITECTURE.md](./ARCHITECTURE.md)** for the design, the risk model, and key tradeoffs.
