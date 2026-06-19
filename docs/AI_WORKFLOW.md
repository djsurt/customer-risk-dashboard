# AI-Assisted Development — one worked example

The whole project was built in an agentic **Claude Code** session: plan the architecture → scaffold → build the pipeline → wire the UI, with a `pytest` suite as the correctness guardrail. Below is one concrete slice that shows the *validate-don't-trust* loop.

### What I was building

The deterministic **risk-scoring + enrichment** layer, calibrated so the seed data lands on the exact outcomes the spec's test procedure expects (repeated complaints → high, low engagement → flagged, casual data → not flagged, repeats → grouped).

### How I prompted

> *"Design the risk model as transparent weighted signals (not an LLM call), with an offline keyword fallback for enrichment so it runs without an API key. Map mention_count (post-dedup) to a 'repetition' signal. Then seed 6 customers covering the test cases and verify the levels."*

Claude wrote `risk.py`, the enrichment fallback, the seed dataset, and a small inspection script in one pass.

### What worked

- The **rules + grounded-LLM split** came out clean on the first try: a testable score, with the LLM only writing the narrative from the computed signals. That separation is the part I most wanted and it held up.
- Building an **offline deterministic fallback** alongside the LLM path meant I could iterate the whole pipeline — and run the demo — with no API key and instant feedback.

### What didn't (and how I caught it)

First seed run, two customers were wrong: **Umbrella** (pure praise) showed *Medium*, and a "Thanks again…" note was being scored negative. Running the pipeline and **reading the actual per-event classifications** surfaced the cause:

```
cat=other  actionable=True  sev=2  sent=-0.3   "Thanks again for the quick help last week, all good 🙏"
```

Two bugs the model's first draft introduced: (1) long positive messages fell through to an actionable "general message" instead of `praise`; (2) the word **"again"** was in the negative-keyword list, so *"Thanks again"* read as frustration. I had Claude tighten the classifier (positive + no-negative ⇒ non-actionable praise; drop "again" from the negative/urgency lexicons), re-seeded, and the six customers snapped to the intended High/High/Med/Med/Low/Low spread.

### How I validated the output

- **Ran it, didn't eyeball it:** seeded → inspected the computed levels, issues, and narratives after every change.
- **Locked it with tests:** the behaviors became `tests/test_risk.py`, `test_group.py`, `test_enrich.py` (incl. a regression test for the "thanks again" bug) — `make test` → 13 passing. These are the artifact proving the AI's output was checked, not trusted.
- **End-to-end:** drove the live path (`simulate.py escalate-stark`) and confirmed an account flips Low → High and the SSE update reaches the dashboard.

**Takeaway:** Claude moved the build at high speed, but the leverage came from pairing it with things that *catch* mistakes — a runnable offline pipeline for instant feedback and a deterministic test suite as the source of truth.
