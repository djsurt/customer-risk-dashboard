"""Shape DB rows into the JSON the frontend consumes."""

from __future__ import annotations

from sqlmodel import Session, select

from app.models import Customer, CustomerHealth, Event, Issue

_RISK_ORDER = {"high": 0, "medium": 1, "low": 2}


def _iso(dt) -> str | None:
    return dt.isoformat() if dt else None


def _event_brief(e: Event) -> dict:
    return {
        "id": e.id,
        "author": e.author,
        "text": e.text,
        "ts": _iso(e.ts),
        "kind": e.kind,
        "category": e.category,
        "sentiment": e.sentiment,
        "is_actionable": e.is_actionable,
        "issue_id": e.issue_id,
    }


def customer_summary(session: Session, customer: Customer) -> dict:
    health = session.get(CustomerHealth, customer.id)
    open_issues = session.exec(
        select(Issue).where(Issue.customer_id == customer.id, Issue.status != "resolved")
    ).all()
    last_event = session.exec(
        select(Event).where(Event.customer_id == customer.id).order_by(Event.ts.desc())
    ).first()
    return {
        "id": customer.id,
        "external_id": customer.external_id,
        "name": customer.name,
        "plan": customer.plan,
        "segment": customer.segment,
        "risk_level": health.risk_level if health else "low",
        "risk_score": health.risk_score if health else 0.0,
        "explanation": health.explanation if health else "",
        "top_signal": health.top_signal if health else "",
        "next_action": health.next_action if health else "",
        "most_relevant_signal": (health.signals or {}).get("most_relevant_signal", "") if health else "",
        "open_issue_count": len(open_issues),
        "last_activity": _iso(last_event.ts) if last_event else None,
        "computed_at": _iso(health.computed_at) if health else None,
    }


def list_customers(session: Session) -> list[dict]:
    customers = session.exec(select(Customer)).all()
    rows = [customer_summary(session, c) for c in customers]
    rows.sort(key=lambda r: (_RISK_ORDER.get(r["risk_level"], 3), -r["risk_score"]))
    return rows


def customer_detail(session: Session, customer: Customer) -> dict:
    summary = customer_summary(session, customer)
    health = session.get(CustomerHealth, customer.id)

    issues = session.exec(
        select(Issue).where(Issue.customer_id == customer.id).order_by(Issue.severity.desc(), Issue.mention_count.desc())
    ).all()
    events = session.exec(
        select(Event).where(Event.customer_id == customer.id).order_by(Event.ts.desc())
    ).all()

    by_issue: dict[int, list[Event]] = {}
    for e in events:
        if e.issue_id is not None:
            by_issue.setdefault(e.issue_id, []).append(e)

    issue_dicts = []
    for i in issues:
        members = sorted(by_issue.get(i.id, []), key=lambda e: e.ts)
        issue_dicts.append({
            "id": i.id,
            "title": i.title,
            "category": i.category,
            "status": i.status,
            "severity": i.severity,
            "mention_count": i.mention_count,
            "first_seen": _iso(i.first_seen),
            "last_seen": _iso(i.last_seen),
            "events": [_event_brief(e) for e in members],
        })

    return {
        **summary,
        "signals": (health.signals or {}).get("breakdown", []) if health else [],
        "issues": issue_dicts,
        "timeline": [_event_brief(e) for e in events],
    }
