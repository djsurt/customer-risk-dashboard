# Architecture & Design Notes

## The flow

```
Slack-shaped events                FastAPI backend                         React UI
(seed + simulator)   ──POST──▶   enrich ─▶ group/dedup ─▶ score ─▶ synthesize   ──▶  Dashboard
                                    │          │            │          │              + Detail
                                 Haiku      fastembed    rules      Sonnet        ◀──SSE── (live)
                                    └──────────────── SQLite ───────────────┘
```

Every customer message is **enriched** into structured fields, **grouped** with similar messages into a de-duplicated *issue*, fed into a deterministic **risk score**, and turned into an FDE-facing **narrative**. Results land in SQLite; the dashboard reads them and refreshes over Server-Sent Events.

**Stack:** FastAPI + SQLite (SQLModel) · Claude (`anthropic` SDK) · `fastembed` local embeddings · React/Vite/TS + Tailwind + TanStack Query. Chosen to be (a) trivial to run locally and (b) fast to build in the time box.

---

## 1. Enrichment — making messy text structured

Each event gets one cheap **Claude Haiku** call (`messages.parse` with a Pydantic schema, so output is guaranteed valid) producing:

`category · sentiment(-1..1) · is_actionable · canonical_topic · severity(1–5)`

The key field is **`canonical_topic`** — a normalized short phrase. "Login is broken", "still can't log in", and "any update on login?" all normalize to *"login / authentication failure"*. This is what makes de-duplication work downstream.

`is_actionable` is where **noise filtering** happens: praise and casual chit-chat are marked non-actionable and never create an issue, so they contribute nothing to risk. This is how *"irrelevant/casual data should not be flagged"* is satisfied at the source.

> **No-API-key fallback.** If `ANTHROPIC_API_KEY` is absent, enrichment uses a keyword classifier with the same canonical-topic normalization. The whole pipeline — dedup, scoring, the demo — runs offline. This keeps the project runnable for a reviewer who hasn't set up a key, and made iteration fast during development.

## 2. Grouping / de-duplication — embeddings

For each actionable event we embed its canonical topic **locally** (`fastembed`, `bge-small`, no API key) and compare (cosine) to the centroids of the customer's *open* issues. Above the threshold (0.78) → attach to that issue (bump `mention_count`, update the running-mean centroid, escalate severity); otherwise → open a new issue.

This is **incremental** (works as events stream in, not just in batch) and turns "the same complaint three times" into **one issue with `mention_count = 3`** — which then becomes a first-class risk signal rather than triple-counted noise.

If embeddings can't load (fully offline first run), grouping falls back to matching on the normalized topic string — which still collapses paraphrases, because enrichment already normalized them.

> **Tradeoff:** embeddings handle phrasing variance an LLM-per-pair matcher would too, but deterministically, cheaply, and with no extra API. The cost is a one-time model download.

## 3. Risk detection — transparent rules + grounded narrative

Risk is **not** "ask the LLM for a level." It's a deterministic, weighted sum of signals (see `app/pipeline/risk.py`):

| Signal | Why it matters | Points |
|---|---|---|
| Unresolved issues | volume of open problems | 1.5 × min(n, 3) |
| **Repetition** (post-dedup `mention_count`) | a complaint raised 3× is louder than once | +3 (≥3), +1.5 (2) |
| Worst-issue severity | outages/payments outweigh nits | +3 / +2 / +1 |
| Negative sentiment | frustration is a leading indicator | +2 / +1 |
| Billing/payment failure | concrete churn driver | +3 |
| Churn language | "evaluating alternatives" | +4 |
| Low engagement | days since last activity | +2 (≥14d), +1 (≥7d) |
| Stalled onboarding | onboarding open + gone quiet | +2 |

Bands: **≥7 high · ≥3 medium · else low** (constants in `risk.py`, easy to tune).

Then **Claude Sonnet** writes the `explanation`, `most_relevant_signal`, and `next_action` — but it's **grounded**: it only sees the computed signals and issues and is told to explain them, not invent a level. So the prose can never disagree with the score, and the recommendation is concrete (*"Follow up on the unresolved login failure — raised 4×, last seen today"*), not a platitude.

**Why split score from narrative?** The score is transparent, testable (`make test`), and tunable; the LLM does what it's good at (fluent, specific language). The dashboard's "why flagged" panel shows the exact point breakdown, so a human can audit any decision.

**Assumptions** (the spec invites these): risk is about *unresolved* signals in a recent window; repetition and recency dominate; positive/casual messages are explicitly zero-weight; a brand-new quiet account isn't auto-risky (engagement only fires alongside an open issue or real history).

## 4. Realtime

Ingestion runs the (blocking) pipeline in a threadpool, then publishes to an in-process broadcaster. The UI holds one **SSE** connection (`GET /api/stream`); on each `health.updated` it invalidates its TanStack Query cache and refetches — sub-second, no polling. SSE was chosen over WebSockets (one-way is all we need) and over polling (cleaner, and it *feels* live in the demo). Polling would be a two-line fallback.

---

## Key tradeoffs (given ~15–20h)

- **Mocked Slack, not a real integration** — the dedup/sentiment requirements are richest in chat, and a self-contained mock is reliable for a reviewer to run and lets me script the exact test cases. The event schema is Slack-shaped so a real webhook drops in.
- **Rules + LLM hybrid, not pure-LLM risk** — explainable and testable beats a black box, at the cost of hand-tuned weights.
- **Local embeddings, not an embeddings API** — no second key, deterministic, offline; costs a model download.
- **SQLite, synchronous pipeline** — zero-setup and plenty for this scale; a queue/Postgres would be the obvious productionization.
- **Offline fallback everywhere** — more code, but the demo never hard-depends on a network/key.

## How AI was used

This project was built with **Claude Code** (Opus). The architecture, the risk-signal taxonomy, the enrichment/dedup/scoring split, and the full implementation were developed in an agentic session — design first (with the model choices grounded against current Claude model docs), then build, with the deterministic `pytest` suite as the guardrail that the AI's output was *validated* against rather than trusted. See **[docs/AI_WORKFLOW.md](./docs/AI_WORKFLOW.md)** for a concrete prompt → outcome example, what worked, what didn't, and how output was checked. At runtime, Claude does the two things LLMs are genuinely best at here — messy-text classification (Haiku) and grounded summarization (Sonnet) — while deterministic code owns anything that needs to be correct, repeatable, and auditable.
