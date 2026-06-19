"""Narrative synthesis: turn the structured signal bundle into FDE-facing prose.

LLM path (Claude Sonnet) is *grounded* in the computed signals and open issues, so
it explains the score rather than inventing a risk level. Deterministic templates
provide the same three fields when the LLM is unavailable.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app import config
from app.clock import utcnow
from app.llm import structured
from app.models import Customer, Event, Issue
from app.pipeline.risk import HealthResult


class HealthNarrative(BaseModel):
    explanation: str = Field(description="1-2 sentences on what's going on, grounded in the signals.")
    most_relevant_signal: str = Field(description="The single most important recent signal, quoted/specific.")
    next_action: str = Field(description="ONE concrete next step referencing a real issue + recency. No platitudes.")


_SYNTH_SYSTEM = """You are an assistant to a Forward-Deployed Engineer (FDE) triaging B2B customers.
You are given a customer's pre-computed risk signals and open issues. Do NOT invent facts or change
the risk level — only explain what the signals already say, and recommend the single best next action.

Rules:
- explanation: 1-2 plain sentences. Reference the concrete issue(s), not generic advice.
- most_relevant_signal: the one recent thing that matters most (quote the issue/message).
- next_action: ONE specific, doable step that names the issue and its recency.
  GOOD: "Follow up on the unresolved login failure first raised Tuesday — now mentioned 3x."
  BAD: "Improve the customer relationship." / "Monitor the account."
If risk is low and there are no open issues, say the account looks healthy and suggest a light-touch check-in."""


def _issue_line(i: Issue, now: datetime) -> str:
    age = (now - i.first_seen).days
    last = (now - i.last_seen).days
    return (f'- "{i.title}" [{i.category or "n/a"}] severity={i.severity} '
            f'mentions={i.mention_count} status={i.status} '
            f'first_seen={age}d_ago last_seen={last}d_ago')


def synthesize(
    customer: Customer,
    health: HealthResult,
    issues: list[Issue],
    recent_events: list[Event],
    now: datetime | None = None,
) -> dict:
    now = now or utcnow()
    open_issues = [i for i in issues if i.status != "resolved"]

    signal_lines = "\n".join(f"- {s.label}: {s.detail} (+{s.points})" for s in health.signals) or "- none"
    issue_lines = "\n".join(_issue_line(i, now) for i in open_issues) or "- none"
    sample_msgs = "\n".join(
        f'  · "{e.text}"' for e in sorted(recent_events, key=lambda e: e.ts, reverse=True)[:6]
        if e.is_actionable
    ) or "  · (no actionable messages)"

    user = (
        f"Customer: {customer.name} (plan={customer.plan}, segment={customer.segment})\n"
        f"Risk level: {health.risk_level} (score {health.risk_score})\n\n"
        f"Signals firing:\n{signal_lines}\n\n"
        f"Open issues:\n{issue_lines}\n\n"
        f"Recent actionable messages:\n{sample_msgs}\n"
    )

    parsed = structured(
        model=config.SYNTH_MODEL,
        system=_SYNTH_SYSTEM,
        user=user,
        schema=HealthNarrative,
        max_tokens=400,
    )
    if parsed is not None:
        return parsed.model_dump()

    return _template(customer, health, open_issues, now)


def _template(customer: Customer, health: HealthResult, open_issues: list[Issue], now: datetime) -> dict:
    if not open_issues and health.risk_level == "low":
        return {
            "explanation": f"{customer.name} looks healthy — no unresolved issues and positive/neutral signals.",
            "most_relevant_signal": "No risk signals in the recent window.",
            "next_action": f"Light-touch check-in with {customer.name} to confirm things are going well.",
        }

    worst = max(open_issues, key=lambda i: (i.severity, i.mention_count)) if open_issues else None
    top_two = ", ".join(s.detail for s in health.signals[:2]) or health.top_signal
    explanation = f"{customer.name} is {health.risk_level} risk: {top_two}."

    if worst is None:
        next_action = f"Reach out to {customer.name} for a quick health check."
    elif worst.category == "billing":
        next_action = f'Resolve the billing issue "{worst.title}" with the customer and confirm a successful charge.'
    elif "churn" in worst.title.lower():
        next_action = f'Escalate: schedule a retention call with {customer.name} about "{worst.title}".'
    else:
        last = (now - worst.last_seen).days
        recency = "today" if last == 0 else f"{last}d ago"
        mentions = f" (raised {worst.mention_count}x)" if worst.mention_count > 1 else ""
        next_action = f'Follow up on the unresolved "{worst.title}"{mentions}, last mentioned {recency}.'

    return {
        "explanation": explanation,
        "most_relevant_signal": health.top_signal,
        "next_action": next_action,
    }
