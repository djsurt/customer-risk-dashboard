"""De-duplication: near-duplicate signals collapse into one issue; distinct
topics open separate issues. We force the canonical-topic fallback path so the
test is deterministic and doesn't depend on the embedding model download."""

from __future__ import annotations

import pytest
from sqlmodel import SQLModel, Session, create_engine, select

from app.models import Customer, Event, Issue
from app.pipeline import group


@pytest.fixture
def session(monkeypatch):
    # Force the deterministic topic-equality matching path.
    monkeypatch.setattr(group, "embed", lambda _t: None)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        cust = Customer(external_id="x", name="X")
        s.add(cust)
        s.flush()
        yield s, cust.id


def _add(session, cid, text, topic, severity):
    e = Event(customer_id=cid, text=text, canonical_topic=topic, severity=severity,
              is_actionable=True, category="complaint")
    session.add(e)
    session.flush()
    return group.assign_issue(session, e)


def test_duplicate_phrasings_group_into_one_issue(session):
    s, cid = session
    i1 = _add(s, cid, "Login is broken", "login / authentication failure", 4)
    i2 = _add(s, cid, "Still can't log in", "login / authentication failure", 5)
    i3 = _add(s, cid, "Any update on login?", "login / authentication failure", 3)

    assert i1.id == i2.id == i3.id
    assert i1.mention_count == 3
    assert i1.severity == 5  # escalates to the worst observed severity

    issues = s.exec(select(Issue).where(Issue.customer_id == cid)).all()
    assert len(issues) == 1


def test_outage_paraphrases_group_via_canonical_topic(session):
    # Regression: three differently-worded outage messages share one canonical
    # topic and must collapse into a single issue (they previously split into 3
    # when grouping keyed on the LLM's free-text topic). See enrich.CanonicalTopic.
    i1 = _add(session[0], session[1], "Our dashboard is completely down right now",
              "service outage / availability", 5)
    i2 = _add(session[0], session[1], "Still down on our end — impacting production reporting",
              "service outage / availability", 5)
    i3 = _add(session[0], session[1], "Been down 30 min now and it's blocking the team",
              "service outage / availability", 5)

    assert i1.id == i2.id == i3.id
    assert i1.mention_count == 3
    issues = session[0].exec(select(Issue).where(Issue.customer_id == session[1])).all()
    assert len(issues) == 1


def test_exact_topic_groups_even_with_embeddings(monkeypatch, session):
    # Same canonical topic must group even when an embedding model is present and
    # scores the two phrasings as dissimilar. We stub embed() to return orthogonal
    # vectors (cosine 0), so only the exact-topic match can group them.
    vectors = iter([[1.0, 0.0], [0.0, 1.0]])
    monkeypatch.setattr(group, "embed", lambda _t: next(vectors))
    a = _add(session[0], session[1], "Login is broken", "login / authentication failure", 4)
    b = _add(session[0], session[1], "Cannot sign in at all", "login / authentication failure", 5)
    assert a.id == b.id
    assert a.mention_count == 2


def test_distinct_topics_open_separate_issues(session):
    s, cid = session
    login = _add(s, cid, "Login broken", "login / authentication failure", 4)
    billing = _add(s, cid, "Payment failed", "billing / payment problem", 5)

    assert login.id != billing.id
    issues = s.exec(select(Issue).where(Issue.customer_id == cid)).all()
    assert len(issues) == 2


def test_cosine_bounds():
    assert group.cosine([1, 0, 0], [1, 0, 0]) == pytest.approx(1.0)
    assert group.cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert group.cosine([], [1, 2]) == 0.0
