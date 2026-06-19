"""Deterministic risk scoring.

Risk is computed from transparent, weighted signals — not by asking an LLM for a
level. Each signal contributes points; the sum maps to low/medium/high. The same
breakdown powers the dashboard's "why flagged" panel and grounds the LLM
synthesis, so the narrative can never disagree with the score.

Assumptions (documented in ARCHITECTURE.md):
- Casual/praise chatter is non-actionable upstream and never creates an issue, so
  it contributes 0 — irrelevant data is not flagged.
- Repetition matters: one issue mentioned 3x (after dedup) is riskier than one
  mention, so mention_count is a first-class signal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from app import config
from app.clock import utcnow
from app.models import Customer, Event, Issue

# Band thresholds (tunable). Documented in the write-up.
HIGH_THRESHOLD = 7.0
MEDIUM_THRESHOLD = 3.0


@dataclass
class Signal:
    key: str
    label: str          # short human label for the UI
    detail: str         # specifics ("3 mentions of login failure")
    points: float


@dataclass
class HealthResult:
    risk_level: str
    risk_score: float
    top_signal: str
    signals: list[Signal] = field(default_factory=list)

    def as_signal_dicts(self) -> list[dict]:
        return [s.__dict__ for s in self.signals]


def _band(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "high"
    if score >= MEDIUM_THRESHOLD:
        return "medium"
    return "low"


def compute_health(
    customer: Customer,
    events: list[Event],
    issues: list[Issue],
    now: Optional[datetime] = None,
) -> HealthResult:
    now = now or utcnow()
    open_issues = [i for i in issues if i.status != "resolved"]
    actionable = [e for e in events if e.is_actionable]

    signals: list[Signal] = []

    # 1. Unresolved issues (volume).
    if open_issues:
        pts = min(len(open_issues), 3) * 1.5
        signals.append(Signal(
            "open_issues", "Unresolved issues",
            f"{len(open_issues)} open issue(s) awaiting follow-up", pts,
        ))

    # 2. Repetition / escalation (post-dedup mention counts).
    max_mentions = max((i.mention_count for i in open_issues), default=1)
    if max_mentions >= 3:
        loud = max(open_issues, key=lambda i: i.mention_count)
        signals.append(Signal(
            "repetition", "Repeated complaint",
            f'"{loud.title}" raised {max_mentions}x', 3.0,
        ))
    elif max_mentions == 2:
        loud = max(open_issues, key=lambda i: i.mention_count)
        signals.append(Signal(
            "repetition", "Recurring complaint",
            f'"{loud.title}" raised twice', 1.5,
        ))

    # 3. Severity of the worst open issue.
    max_sev = max((i.severity for i in open_issues), default=0)
    if max_sev >= 5:
        signals.append(Signal("severity", "Critical issue", "A critical-severity issue is open", 3.0))
    elif max_sev == 4:
        signals.append(Signal("severity", "High-severity issue", "A high-severity issue is open", 2.0))
    elif max_sev == 3:
        signals.append(Signal("severity", "Moderate issue", "A moderate-severity issue is open", 1.0))

    # 4. Negative sentiment (most negative recent actionable message).
    if actionable:
        min_sent = min((e.sentiment or 0.0) for e in actionable)
        if min_sent <= -0.5:
            signals.append(Signal("sentiment", "Negative sentiment", "Strongly negative recent message", 2.0))
        elif min_sent <= -0.2:
            signals.append(Signal("sentiment", "Mild frustration", "Mildly negative recent message", 1.0))

    # 5. Billing / payment failure.
    if any((i.category == "billing" and i.severity >= 4) for i in open_issues) or \
       any(("billing" in (e.canonical_topic or "") and (e.severity or 0) >= 5) for e in actionable):
        signals.append(Signal("billing", "Payment problem", "A billing/payment failure is unresolved", 3.0))

    # 6. Churn risk language.
    if any("churn" in (i.title or "").lower() for i in open_issues) or \
       any("churn" in (e.canonical_topic or "").lower() for e in actionable):
        signals.append(Signal("churn", "Churn risk", "Customer mentioned cancelling / alternatives", 4.0))

    # 7. Low engagement.
    last_ts = max((e.ts for e in events), default=None)
    if last_ts is not None:
        days_idle = (now - last_ts).days
        if days_idle >= 14:
            signals.append(Signal("engagement", "Low engagement", f"No activity in {days_idle} days", 2.0))
        elif days_idle >= 7:
            signals.append(Signal("engagement", "Cooling off", f"No activity in {days_idle} days", 1.0))

    # 8. Stalled onboarding.
    onboarding_open = [i for i in open_issues if (i.category == "onboarding")]
    if onboarding_open and last_ts is not None and (now - last_ts).days >= 7:
        signals.append(Signal("onboarding", "Stalled onboarding", "Onboarding blocker with no recent progress", 2.0))

    score = round(sum(s.points for s in signals), 2)
    level = _band(score)
    signals.sort(key=lambda s: s.points, reverse=True)
    top_signal = signals[0].detail if signals else "No risk signals — healthy"

    return HealthResult(risk_level=level, risk_score=score, top_signal=top_signal, signals=signals)
