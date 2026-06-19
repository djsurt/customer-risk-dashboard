"""Risk scoring is deterministic, so we can assert the test-procedure outcomes:
repeated complaints -> high, low engagement -> flagged, casual -> not flagged,
billing failure -> high. These double as the AI-validation artifact."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.models import Customer, Event, Issue
from app.pipeline.risk import compute_health

NOW = datetime(2026, 6, 17, 12, 0, 0)


def _cust() -> Customer:
    return Customer(id=1, external_id="x", name="X")


def _event(text, sentiment, topic, severity, days_ago=0, actionable=True):
    return Event(
        customer_id=1, text=text, sentiment=sentiment, canonical_topic=topic,
        severity=severity, is_actionable=actionable, ts=NOW - timedelta(days=days_ago),
    )


def _issue(title, category, severity, mentions, days_ago=1):
    return Issue(
        id=1, customer_id=1, title=title, category=category, severity=severity,
        mention_count=mentions, status="open",
        first_seen=NOW - timedelta(days=days_ago), last_seen=NOW - timedelta(days=days_ago),
    )


def test_repeated_complaints_are_high():
    issues = [_issue("login / authentication failure", "complaint", 5, mentions=4)]
    events = [_event("still can't log in", -0.8, "login / authentication failure", 5, days_ago=0)]
    h = compute_health(_cust(), events, issues, now=NOW)
    assert h.risk_level == "high"
    assert any(s.key == "repetition" for s in h.signals)


def test_billing_failure_is_high():
    issues = [_issue("billing / payment problem", "billing", 5, mentions=2)]
    events = [_event("payment didn't go through", -0.6, "billing / payment problem", 5)]
    h = compute_health(_cust(), events, issues, now=NOW)
    assert h.risk_level == "high"
    assert any(s.key == "billing" for s in h.signals)


def test_low_engagement_is_flagged():
    # One onboarding issue, then 18 days of silence -> medium (flagged, not high).
    issues = [_issue("onboarding / setup blocker", "onboarding", 3, mentions=1, days_ago=18)]
    events = [_event("starting onboarding", 0.0, "onboarding / setup blocker", 3, days_ago=18)]
    h = compute_health(_cust(), events, issues, now=NOW)
    assert h.risk_level == "medium"
    assert any(s.key == "engagement" for s in h.signals)
    assert any(s.key == "onboarding" for s in h.signals)


def test_casual_chatter_is_not_flagged():
    # Non-actionable praise/casual creates no issues -> low risk, score 0.
    events = [
        _event("Happy Friday team!", 0.4, "casual chatter", 1, days_ago=2, actionable=False),
        _event("Love the new dashboard, thanks!", 1.0, "positive feedback", 1, days_ago=1, actionable=False),
    ]
    h = compute_health(_cust(), events, [], now=NOW)
    assert h.risk_level == "low"
    assert h.risk_score == 0.0


def test_churn_language_dominates():
    issues = [_issue("churn risk / cancellation", "complaint", 5, mentions=1)]
    events = [_event("we'll reconsider and look at alternatives", -0.7, "churn risk / cancellation", 5)]
    h = compute_health(_cust(), events, issues, now=NOW)
    assert h.risk_level == "high"
    assert any(s.key == "churn" for s in h.signals)


def test_healthy_customer_has_no_signals():
    # No events and no issues -> score 0, low, explanatory top_signal.
    h = compute_health(_cust(), [], [], now=NOW)
    assert h.risk_level == "low"
    assert h.risk_score == 0.0
    assert h.signals == []
    assert h.top_signal == "No risk signals — healthy"


def test_band_thresholds():
    from app.pipeline.risk import _band

    assert _band(0.0) == "low"
    assert _band(2.99) == "low"
    assert _band(3.0) == "medium"      # MEDIUM_THRESHOLD is inclusive
    assert _band(6.99) == "medium"
    assert _band(7.0) == "high"        # HIGH_THRESHOLD is inclusive


def test_cooling_off_is_milder_than_low_engagement():
    # 7-13 days idle is "Cooling off" (1pt), distinct from >=14 day "Low engagement".
    issues = [_issue("onboarding / setup blocker", "onboarding", 3, mentions=1, days_ago=8)]
    events = [_event("starting onboarding", 0.0, "onboarding / setup blocker", 3, days_ago=8)]
    h = compute_health(_cust(), events, issues, now=NOW)
    eng = next(s for s in h.signals if s.key == "engagement")
    assert eng.label == "Cooling off"
    assert eng.points == 1.0


def test_severity_bands_scale_with_worst_issue():
    # severity 4 -> "High-severity" (2pts); severity 3 -> "Moderate" (1pt).
    high = compute_health(
        _cust(), [_event("x", -0.1, "product error / bug", 4)],
        [_issue("product error / bug", "complaint", 4, mentions=1)], now=NOW,
    )
    sev_high = next(s for s in high.signals if s.key == "severity")
    assert sev_high.label == "High-severity issue" and sev_high.points == 2.0

    mod = compute_health(
        _cust(), [_event("x", -0.1, "product error / bug", 3)],
        [_issue("product error / bug", "complaint", 3, mentions=1)], now=NOW,
    )
    sev_mod = next(s for s in mod.signals if s.key == "severity")
    assert sev_mod.label == "Moderate issue" and sev_mod.points == 1.0


def test_open_issues_volume_is_capped():
    # More than 3 open issues still only contributes 3 * 1.5 = 4.5 points.
    issues = [_issue(f"issue {n}", "complaint", 2, mentions=1) for n in range(5)]
    for n, i in enumerate(issues):
        i.id = n + 1
    h = compute_health(_cust(), [_event("x", -0.1, "product error / bug", 2)], issues, now=NOW)
    vol = next(s for s in h.signals if s.key == "open_issues")
    assert vol.points == 4.5


def test_resolved_issues_are_excluded():
    issues = [_issue("login / authentication failure", "complaint", 5, mentions=4)]
    issues[0].status = "resolved"
    h = compute_health(_cust(), [], issues, now=NOW)
    # Resolved issue contributes nothing: no open_issues/repetition/severity signals.
    assert all(s.key not in {"open_issues", "repetition", "severity"} for s in h.signals)


def test_signals_sorted_by_points_and_top_signal_matches():
    issues = [_issue("login / authentication failure", "complaint", 5, mentions=4)]
    events = [_event("still can't log in", -0.8, "login / authentication failure", 5)]
    h = compute_health(_cust(), events, issues, now=NOW)
    points = [s.points for s in h.signals]
    assert points == sorted(points, reverse=True)
    assert h.top_signal == h.signals[0].detail


def test_as_signal_dicts_round_trips_fields():
    h = compute_health(
        _cust(), [_event("x", -0.1, "product error / bug", 3)],
        [_issue("product error / bug", "complaint", 3, mentions=1)], now=NOW,
    )
    dicts = h.as_signal_dicts()
    assert dicts and all({"key", "label", "detail", "points"} <= d.keys() for d in dicts)
