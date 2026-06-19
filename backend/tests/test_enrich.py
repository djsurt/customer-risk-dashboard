"""Deterministic enrichment fallback: complaints are actionable & negative;
praise/casual are non-actionable; paraphrases share a canonical topic (so they
dedup downstream). Runs with USE_LLM off (the default in CI)."""

from __future__ import annotations

from app.pipeline.enrich import _fallback, _system_event, enrich_text


def test_login_paraphrases_share_topic():
    a = _fallback("Login is broken this morning")
    b = _fallback("Still can't log in on our end")
    c = _fallback("Any update on the login issue?")
    assert a.canonical_topic == b.canonical_topic == c.canonical_topic
    assert all(x.is_actionable for x in (a, b, c))


def test_praise_is_not_actionable():
    e = _fallback("Just wanted to say the new dashboard is great — our analysts love it. Thanks!")
    assert e.category == "praise"
    assert e.is_actionable is False


def test_casual_is_not_actionable():
    e = _fallback("Happy Friday team! 🎉")
    assert e.category == "casual"
    assert e.is_actionable is False


def test_thanks_again_is_not_negative():
    # Regression: "again" must not flip a positive note negative.
    e = _fallback("Thanks again for the quick help last week, all good on our end 🙏")
    assert e.is_actionable is False
    assert e.sentiment >= 0


def test_payment_failure_is_high_severity():
    e = _fallback("Our payment was declined and the invoice is unpaid")
    assert e.category == "billing"
    assert e.severity >= 4


def test_outage_paraphrases_share_topic():
    a = _fallback("Our dashboard is completely down right now")
    b = _fallback("Still down on our end, blocking the team")
    assert a.canonical_topic == b.canonical_topic == "service outage / availability"
    assert all(x.is_actionable for x in (a, b))


def test_performance_complaint_maps_to_latency_topic():
    e = _fallback("The dashboard is really slow and keeps timing out")
    assert e.canonical_topic == "performance / latency"
    assert e.is_actionable is True


def test_churn_language_is_actionable_and_critical():
    e = _fallback("We're evaluating a competitor and may not renew")
    assert e.canonical_topic == "churn risk / cancellation"
    assert e.category == "complaint"
    assert e.severity == 5
    assert e.is_actionable is True


def test_urgency_cue_nudges_severity_and_sentiment():
    # "still" / "urgent" bump severity by one and force sentiment negative.
    calm = _fallback("Login is broken")
    urgent = _fallback("Login is still broken, this is urgent")
    assert urgent.severity == min(5, calm.severity + 1)
    assert urgent.sentiment <= -0.3


def test_sentiment_is_clamped_to_unit_range():
    e = _fallback("thanks thank you great awesome love amazing perfect excellent nice")
    assert -1.0 <= e.sentiment <= 1.0


def test_question_with_no_issue_keywords_is_general_question():
    e = _fallback("Quick one — where can I find last month's report?")
    assert e.canonical_topic == "general question"
    assert e.category == "question"


def test_system_payment_event_is_billing_critical():
    e = _system_event("payment_failed: invoice INV-204 charge declined")
    assert e.category == "billing"
    assert e.canonical_topic == "billing / payment problem"
    assert e.severity == 5
    assert e.is_actionable is True


def test_system_usage_drop_event_is_usage_decline():
    e = _system_event("usage_drop: weekly active users dropped 40%")
    assert e.category == "usage"
    assert e.canonical_topic == "usage decline / low engagement"
    assert e.severity == 4
    assert e.is_actionable is True


def test_enrich_text_system_kind_bypasses_llm():
    # kind="system" should route through _system_event without an API call.
    e = enrich_text("payment_failed: charge declined", kind="system")
    assert e.category == "billing"
    assert e.severity == 5
