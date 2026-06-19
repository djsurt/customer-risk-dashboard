"""Pipeline orchestration: raw event -> enrich -> group -> score -> synthesize.

These functions are synchronous and DB-session based; the API layer runs them in
a threadpool (they may block on LLM / embedding calls) and publishes SSE updates
afterward.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Session, select

from app.clock import utcnow
from app.models import Customer, CustomerHealth, Event, Issue
from app.pipeline import enrich, group, risk, synthesize


def get_or_create_customer(
    session: Session, external_id: str, name: Optional[str] = None, **kw
) -> Customer:
    customer = session.exec(select(Customer).where(Customer.external_id == external_id)).first()
    if customer is None:
        customer = Customer(external_id=external_id, name=name or external_id, **kw)
        session.add(customer)
        session.flush()
    return customer


def process_event(session: Session, event: Event) -> Event:
    """Enrich a stored event and (if actionable) attach it to an issue."""
    e = enrich.enrich_text(event.text, kind=event.kind)
    event.category = e.category
    event.sentiment = e.sentiment
    event.is_actionable = e.is_actionable
    event.canonical_topic = e.canonical_topic
    event.severity = e.severity
    event.enriched = True
    session.add(event)

    if event.is_actionable:
        group.assign_issue(session, event)
    return event


def recompute_customer(session: Session, customer_id: int, now: Optional[datetime] = None) -> CustomerHealth:
    now = now or utcnow()
    customer = session.get(Customer, customer_id)
    events = session.exec(select(Event).where(Event.customer_id == customer_id)).all()
    issues = session.exec(select(Issue).where(Issue.customer_id == customer_id)).all()

    result = risk.compute_health(customer, list(events), list(issues), now=now)
    narrative = synthesize.synthesize(customer, result, list(issues), list(events), now=now)

    health = session.get(CustomerHealth, customer_id)
    if health is None:
        health = CustomerHealth(customer_id=customer_id)
    health.risk_level = result.risk_level
    health.risk_score = result.risk_score
    health.top_signal = result.top_signal
    health.explanation = narrative["explanation"]
    health.next_action = narrative["next_action"]
    health.signals = {
        "breakdown": result.as_signal_dicts(),
        "most_relevant_signal": narrative.get("most_relevant_signal", result.top_signal),
    }
    health.computed_at = now
    session.add(health)
    return health


def ingest(session: Session, items: list[dict], now: Optional[datetime] = None) -> list[int]:
    """Ingest raw Slack-shaped events. Returns affected customer ids.

    Each item: {customer_external_id, customer_name?, text, author?, ts?, kind?, thread_ts?}
    """
    now = now or utcnow()
    affected: set[int] = set()

    for item in items:
        customer = get_or_create_customer(
            session,
            external_id=item["customer_external_id"],
            name=item.get("customer_name"),
            plan=item.get("plan", "growth"),
            segment=item.get("segment", "smb"),
        )
        ts = item.get("ts")
        if isinstance(ts, str):
            ts = datetime.fromisoformat(ts)
        event = Event(
            customer_id=customer.id,
            kind=item.get("kind", "message"),
            author=item.get("author", ""),
            text=item.get("text", ""),
            ts=ts or now,
            thread_ts=item.get("thread_ts"),
            raw_json=item,
        )
        session.add(event)
        session.flush()
        process_event(session, event)
        affected.add(customer.id)

    for cid in affected:
        recompute_customer(session, cid, now=now)

    session.commit()
    return sorted(affected)
