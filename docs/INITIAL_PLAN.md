# Nixo Take-Home — Customer Risk Dashboard: Architecture & Build Plan

## Context

**What this is:** Nixo's "Option I" take-home (interview stage). Build a local dashboard that helps a Forward-Deployed Engineer (FDE) stay on top of customer health by ingesting customer signals from **one** source, detecting risk, and surfacing — per customer — a risk level, *why* they're at risk, the most relevant recent signal, and a concrete next action. Budget ~15–20h.

**Why these choices:** The rubric explicitly evaluates **de-duplication of messy text** ("Login is broken" / "Still can't log in" / "Any update on login?") and **negative sentiment / complaints** — both of which are richest in a chat/support source, so we use a **Slack-style support channel**. It's **mocked** (not a real Slack OAuth app) because the evaluator runs the project locally and the spec values mocking equally — a self-contained mock removes external-setup fragility and lets us script events that hit their exact test cases. Stack is **Python/FastAPI + React**; LLM is **Claude** (`anthropic` SDK). We target every core requirement cleanly plus two senior-signal differentiators: **embeddings-based semantic dedup** and a **transparent rule-based + LLM-synthesis hybrid risk model with an audit trail**.

**Intended outcome:** A one-command-ish local app demonstrating the full flow `raw events → enrichment → grouping/dedup → risk scoring → UI`, responsive to new events within ~10s, plus README, an architecture write-up, a 60–120s demo video, and an AI-workflow example.

---

## Architecture overview

```
                          ┌──────────────────────────── FastAPI backend ───────────────────────────┐
 Slack-shaped events      │                                                                          │
 (seed JSON + simulator)  │   POST /api/events ─▶ Enrich (Claude Haiku) ─▶ Group/Dedup (embeddings)   │
        │                 │                          │                          │                    │
        ▼                 │                          ▼                          ▼                    │
  POST /api/events  ──────┼──▶  SQLite  ◀── customers / events / issues / customer_health             │
  POST /api/simulate      │                          ▲                          │                    │
        ▲                 │            Risk score (rules) + Synthesis (Claude Sonnet) ────────────────┤
        │                 │                                                     │                    │
  "Inject event" button   │   GET /api/customers · GET /api/customers/{id} · GET /api/stream (SSE)     │
        │                 └──────────────────────────────────┬───────────────────────────────────────┘
        │                                                    │  JSON + Server-Sent Events
        ▼                                                    ▼
   React UI ───────────────  Dashboard (risk list)  ·  Customer detail ("why flagged" + grouped issues)
```

**Data flow (the required `raw events → processing → insights → UI`):**
1. **Ingest** — Slack-shaped event hits `POST /api/events` (or is replayed by the simulator). Stored raw.
2. **Enrich** — one cheap Claude **Haiku 4.5** call per event → `{category, sentiment, is_actionable, canonical_topic, severity}`. Casual/irrelevant chatter is marked non-actionable here (this is how "irrelevant data → not flagged" is satisfied).
3. **Group/dedup** — embed the canonical topic locally (`fastembed`), attach to an existing open **issue** for that customer if cosine similarity ≥ threshold, else open a new issue. Near-duplicate phrasings collapse into one issue with a `mention_count`.
4. **Score** — deterministic **rule-based** signals → numeric score → `low/medium/high` band; then a Claude **Sonnet 4.6** synthesis call, *grounded in the structured signals*, produces the human-readable `explanation`, `most_relevant_signal`, and concrete `next_action`.
5. **Serve** — REST endpoints feed the UI; an **SSE** stream pushes "customer updated" pings so the dashboard refetches within ~10s.

---

## Tech stack & key libraries

| Layer | Choice | Why |
|---|---|---|
| Backend | **FastAPI + Uvicorn** (Python 3.11+) | Fast to write, async-friendly, trivial SSE. |
| DB | **SQLite** via **SQLModel** (SQLAlchemy+Pydantic) | Zero-setup local file DB, typed models. |
| LLM | **`anthropic`** SDK — Haiku 4.5 (`claude-haiku-4-5`) for enrichment, Sonnet 4.6 (`claude-sonnet-4-6`) for synthesis | Haiku is cheap/fast for per-event classification; Sonnet is the cost/quality sweet spot for per-customer narrative. Use structured outputs (`client.messages.parse(..., output_format=PydanticModel)` → `.parsed_output`) for reliable JSON. No `thinking`/`effort` needed (Haiku doesn't support `effort`). |
| Embeddings | **`fastembed`** (`BAAI/bge-small-en-v1.5`, ONNX/CPU, ~no extra key) | Local, deterministic, no second API key. The "right tool" for dedup. Cosine sim via numpy. |
| Realtime | **SSE** via `sse-starlette` (`EventSourceResponse`) | Push updates → `<10s`. Polling is the documented one-line fallback. |
| Frontend | **React + Vite + TypeScript**, **Tailwind** (+ a few shadcn/ui components), **TanStack Query** | Fast clean dashboard; Query handles fetching + SSE-triggered cache invalidation. |
| Dev runner | `Makefile` (`make install` / `make seed` / `make dev`) | One obvious entry point for the evaluator; `make dev` runs uvicorn + vite together. |

**Standout features (the "+1–2"):** (a) embeddings-based semantic dedup instead of string matching; (b) explainable **rule+LLM hybrid** risk score with a "why flagged" signal breakdown — not a black-box "ask the LLM for a risk level". Both directly map to evaluated criteria ("signals make sense", "reasoning is clear", dedup of repeated signals).

---

## Data model (SQLite / SQLModel)

- **`customer`** — `id, name, plan, segment, created_at`
- **`event`** — `id, customer_id, source('slack'), kind('message'|'system'), author, text, ts, thread_ts, raw_json` + enrichment columns `category, sentiment(-1..1), is_actionable, canonical_topic, severity(1-5), issue_id(FK)`
- **`issue`** — `id, customer_id, title(canonical), status('open'|'ack'|'resolved'), category, first_seen, last_seen, mention_count, centroid(JSON embedding)`
- **`customer_health`** — `customer_id, risk_level, risk_score, explanation, top_signal, next_action, signals(JSON breakdown), computed_at` (the snapshot the dashboard reads)

Event schema mirrors Slack (`channel/user/ts/text/thread_ts`) so a real Slack Events API receiver is a drop-in later — note this in the write-up as the extensibility seam.

---

## Risk model (document assumptions in the write-up)

**Deterministic signals** (computed over a recent window, each contributes weighted points):
- open unresolved `issue` count & max issue age
- **repetition**: max `mention_count` across open issues (a cluster raised 3× is a louder signal than 3 unrelated messages) — ties directly to dedup
- sentiment: average / most-negative recent sentiment
- category severity: `payment_failed` / churn-language / "evaluating alternatives" weighted high; feature request low
- engagement: `days_since_last_activity` (covers "low engagement → flagged")
- onboarding: time since signup with no activation milestone

Sum → bands: e.g. `0–3 low`, `4–7 medium`, `8+ high` (thresholds in a config dict, documented + tunable). Non-actionable casual chatter contributes **0** → casual data never flags.

**LLM synthesis** (Sonnet, structured output, grounded in the signal bundle + top issues): returns `explanation` (1–2 sentences), `most_relevant_signal`, and a concrete `next_action` (must reference a real issue + recency, e.g. *"Follow up on the unresolved login issue first raised Tuesday — now mentioned 3×"*). Separating the **score** (transparent, testable) from the **narrative** (LLM) is the core reasoning story for the write-up and prevents hallucinated risk levels.

---

## Dedup / grouping

Incremental, realtime-friendly: for each actionable event, embed `canonical_topic` with `fastembed`; compare to centroids of the customer's **open** issues; if max cosine ≥ ~0.78 attach (increment `mention_count`, update centroid as running mean, bump `last_seen`), else open a new issue titled from the canonical topic. Documented as tunable; LLM-only "does this match an open issue?" matching is the simpler fallback if embeddings cause setup friction (note this tradeoff).

---

## Seed data & demo trigger (maps to their Test Procedure)

`backend/seed/customers.json` — ~6 fictional customers:
- **Acme** — login complaint in 3 phrasings + frustration → dedup to one issue (mention_count 3) → **HIGH** (repeated complaints + grouping).
- **Globex** — `payment_failed` + unanswered billing question → **HIGH/MED** (failed payments).
- **Initech** — silent 2+ weeks, onboarding milestone unmet → **MED** (low engagement).
- **Umbrella** — praise + casual chit-chat ("happy Friday 🎉", "thanks team!") → **LOW** (irrelevant/casual not flagged).
- **Hooli** — one unresolved feature-blocker → **MED**.

Demo trigger: a **"Inject event / Run scenario"** button (and a `simulate.py` CLI) posts a new escalating complaint to a currently-LOW customer → dashboard moves it to HIGH within ~10s via SSE. Loader: `make seed`.

---

## Critical files to create

```
backend/
  app/main.py            # FastAPI app, routers, SSE endpoint
  app/models.py          # SQLModel tables (above)
  app/db.py              # engine/session, SQLite
  app/llm.py             # Anthropic client wrapper (provider-abstracted; structured-output helpers)
  app/pipeline/enrich.py # Haiku classification (structured output) + casual filter
  app/pipeline/group.py  # fastembed embeddings + incremental issue clustering
  app/pipeline/risk.py   # deterministic signals + bands
  app/pipeline/synthesize.py # Sonnet narrative (explanation/signal/next_action)
  app/pipeline/run.py    # orchestrates enrich→group→score→synthesize per ingest; emits SSE
  app/routers/{events,customers,stream,simulate}.py
  seed/customers.json    # demo dataset
  seed/load.py           # seeding script
  simulate.py            # CLI replayer for the live demo
  tests/test_risk.py     # deterministic risk-band unit tests
  tests/test_group.py    # dedup clustering tests
  requirements.txt
web/
  src/api.ts             # fetch + EventSource (SSE) client
  src/pages/Dashboard.tsx
  src/pages/CustomerDetail.tsx
  src/components/{RiskBadge,SignalBreakdown,IssueList,Timeline,InjectEventButton}.tsx
  src/main.tsx, index.css (Tailwind)
Makefile                 # install / seed / dev
README.md                # run steps, data-source explanation, demo trigger, env vars
ARCHITECTURE.md          # write-up: architecture, risk, dedup, tradeoffs, AI usage
.env.example             # ANTHROPIC_API_KEY=
```

**Reuse (greenfield, so reuse libraries not local code):** `anthropic` structured outputs (`messages.parse` + Pydantic) instead of hand-parsing JSON; `fastembed` + numpy for similarity; `sse-starlette` for SSE; TanStack Query's `refetch`/`invalidateQueries` driven by the SSE `onmessage`. Don't hand-roll any of these.

---

## Build order (~18h)

| # | Milestone | ~h |
|---|---|---|
| M0 | Scaffold: FastAPI + SQLite + Vite/React skeleton, `Makefile`, `.env` | 1.5 |
| M1 | Event schema, `POST /api/events`, seed dataset + loader, customer/event tables | 2 |
| M2 | Enrichment: `llm.py` wrapper + Haiku classification w/ structured output; casual filter | 2 |
| M3 | Dedup: `fastembed` + incremental issue clustering + canonical titles | 2.5 |
| M4 | Risk: deterministic signals + bands + Sonnet synthesis → `customer_health` | 2.5 |
| M5 | API: list/detail endpoints, SSE stream, `/api/simulate` | 1.5 |
| M6 | Frontend: dashboard + detail + realtime wiring + styling | 3 |
| M7 | Seed scenarios matching their tests + pytest for risk & dedup | 1.5 |
| M8 | README, ARCHITECTURE write-up, demo video, AI-workflow capture | 1.5 |

---

## Deliverables (required by the spec)

- **Repo + README**: `make install && make seed && make dev`; how the mocked Slack source works; how to trigger the demo (button / `simulate.py`); env vars (`ANTHROPIC_API_KEY`).
- **Write-up (`ARCHITECTURE.md`)**: architecture, how risk is detected (signals + bands + assumptions), how dedup/grouping works (embeddings + threshold), key tradeoffs (mocked vs real Slack; embeddings vs LLM grouping; rule+LLM hybrid vs pure-LLM; SQLite; SSE vs polling), and how AI tools were used.
- **60–120s demo video**: sample data flowing in → dashboard → a customer flagged HIGH → detail view with supporting context (grouped issues + "why flagged") → recommended next steps → live inject showing realtime update.
- **AI-workflow example**: capture a Claude Code session (this planning session + one build session) — a prompt→response snippet, what worked/didn't, and how output was validated (e.g., pytest on the deterministic risk rules). The hybrid design is itself the "validated, not blindly trusted" story.

---

## Verification (end-to-end)

1. `make install && make seed && make dev` → open the dashboard; confirm 6 customers render sorted by risk with explanation + top signal + next action.
2. Run their four scenarios and confirm: Acme/Globex → **HIGH**, Initech/Hooli → **MED**, Umbrella → **LOW**; Acme's three login phrasings appear as **one** grouped issue (mention_count 3).
3. Click into a HIGH customer → "why flagged" signal breakdown, grouped issues with collapsed duplicate messages, timeline, unresolved items, concrete next steps.
4. Click **Inject event** (or run `python backend/simulate.py escalate-initech`) → Initech moves to HIGH on the dashboard within ~10s (SSE).
5. `cd backend && pytest` → deterministic risk-band and dedup-clustering tests pass (these are the automated guardrail and the AI-validation artifact).
