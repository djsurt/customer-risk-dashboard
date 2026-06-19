# Demo video script (~2 min)

**Setup before recording:** `make seed` then `make dev`; open http://localhost:5173. Have a terminal in `backend/` ready.

| Time | Show | Say |
|---|---|---|
| 0:00–0:12 | Dashboard, customers sorted by risk; point at the "2 high · 2 medium · 2 low" summary. | "An FDE opens this and immediately sees where to focus — customers ranked by risk, each with a one-line reason and a concrete next step." |
| 0:12–0:30 | **Acme Corp** row → note "Login failure raised ×4" and the next-action line. | "Acme is high risk: the same login complaint came in four different ways — the system grouped them into one issue instead of counting them four times." |
| 0:30–0:52 | Click **Acme** → Detail. Walk the **Why flagged** signal bars, then the **grouped issue** expanded to its 4 messages, then the timeline. | "This answers *why*: the exact signals and their weights — repetition, critical severity, negative sentiment — and underneath, the four de-duplicated messages that drove it." |
| 0:52–1:08 | Point at the dark **Recommended next step** banner, then sweep back over the explanation + top signal. | "Everything you read here — the explanation, the single most-relevant signal, and this next step — is written by Claude. But it only sees the signals my code already computed, so it's fluent and specific — 'follow up on the unresolved login failure, raised four times, last seen today' — yet it physically can't disagree with the score. The rules decide the risk; Claude just makes it readable and actionable." |
| 1:08–1:14 | Back to dashboard. Show **Stark Industries** is Low/green. | "Stark looks healthy right now." |
| 1:14–1:32 | Click **"Stark outage (LOW → HIGH)"** inject button (or `simulate.py escalate-stark --stagger 2`). Watch Stark jump to High live. | "Now new events arrive on the support channel — and within about a second, no refresh, Stark flips to high risk with a fresh outage issue. That's the full path: raw events → enrichment → de-dup → scoring → dashboard." |
| 1:32–1:42 | Click **"Wayne: stale onboarding (NEW → MEDIUM)"**. | "A stale onboarding blocker creates a new medium-risk account, showing the low-engagement signal." |
| 1:42–1:55 | Show **Umbrella Co** staying Low after the *umbrella-happy* inject, or type a message in **Custom event**. | "Reviewers can also type their own customer message. Casual praise doesn't move the needle, but concrete blockers do." |

**Optional aside (drop in around 0:30 or the close, if you have room):** "Two Claude calls do different jobs — a cheap, fast model (Haiku) classifies every incoming message into category, sentiment, severity, and the canonical topic that powers de-dup; a stronger one (Sonnet) writes the per-customer narrative. Deliberate model choice, not 'LLM for everything.'"

**One-liner to close:** "Transparent rules decide the risk; Claude classifies the messy text and writes the recommendation — grounded in those rules, so it's fast but fully auditable."
