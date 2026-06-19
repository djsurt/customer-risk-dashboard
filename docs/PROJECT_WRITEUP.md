# Project Write-up

## Architecture

The app is a local customer risk dashboard for a Forward-Deployed Engineer. The backend is FastAPI + SQLite, and the frontend is React/Vite/TypeScript with TanStack Query.

The pipeline is:

1. Ingest Slack-shaped events from the seed data or simulator.
2. Enrich each raw message into structured fields: category, sentiment, actionable status, canonical topic, and severity.
3. Group actionable messages into de-duplicated issues.
4. Compute a deterministic risk score and risk level.
5. Generate an FDE-facing explanation, top signal, and next action.
6. Persist results in SQLite and refresh the UI through Server-Sent Events.

I used SSE instead of WebSockets because updates are one-way: the backend only needs to notify the dashboard that account health changed, and the frontend can refetch through TanStack Query.

## How Risk Is Detected

Risk is not decided by an LLM. It is a transparent weighted score in `backend/app/pipeline/risk.py`, then mapped into low, medium, or high bands.

The score considers:

- Number of unresolved issues.
- Repeated complaints after de-duplication.
- Worst open issue severity.
- Negative sentiment.
- Billing or payment failures.
- Churn or cancellation language.
- Low engagement.
- Stalled onboarding.

The current thresholds are:

- `>= 7`: high risk
- `>= 3`: medium risk
- `< 3`: low risk

This makes the output auditable. The LLM can help explain the result, but the scoring logic remains deterministic and testable.

## Grouping and De-duplication

Only actionable events create issues. Praise and casual chatter are marked non-actionable during enrichment, so they do not create risk.

For grouping, each actionable event has a `canonical_topic`, such as `login / authentication failure` or `billing / payment problem`. The app embeds that topic locally with `fastembed` and compares it to the centroids of the customer's existing open issues. If similarity passes the configured threshold, the message attaches to the existing issue and increments `mention_count`; otherwise a new issue is created.

There is also a fallback path: if embeddings are unavailable, the system matches on the normalized canonical topic. That keeps the demo runnable even without the embedding model loaded.

This means repeated messages like "login is broken", "still can't log in", and "any update on login?" collapse into one issue rather than three separate issues.

## Key Tradeoffs

- I used a mocked Slack-style source instead of a real Slack integration. The event shape is close to Slack, so a webhook could be added later, but the mock keeps the project self-contained and easy to review.
- I used deterministic risk scoring instead of pure LLM classification. This is more explainable and testable, though it requires hand-tuned weights.
- I used local embeddings instead of an embeddings API. This avoids another external key and keeps grouping deterministic, but it adds a one-time model download.
- I used SQLite and a synchronous pipeline because the project is small and local. In production, I would likely move ingestion and scoring to a background queue and use Postgres.
- I added offline fallbacks for enrichment and synthesis. That adds code, but it means the app can still run without an API key.

## How I Used AI Tools

AI was used in two places.

At runtime, Claude is used for the parts that benefit from language understanding:

- Haiku enriches messy customer messages into structured fields.
- Sonnet writes the customer-facing explanation, most relevant signal, and next action from the computed score and grouped issues.

The important correctness paths are still deterministic: grouping, risk scoring, thresholds, and tests.

During development, I used AI coding tools to move faster on architecture, implementation, UI iteration, and documentation. I validated the generated work by running the seeded pipeline, checking the computed outcomes, and adding tests for enrichment, grouping, and risk behavior. One useful example was catching a classifier bug where "Thanks again" was treated as negative because of the word "again"; that became a regression test instead of relying on the model's first answer.
