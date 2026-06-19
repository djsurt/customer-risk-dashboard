"""Named demo scenarios for the live realtime demo (the 'Inject event' button
and the simulate.py CLI). Each scenario is a list of Slack-shaped events that
get ingested now, so the dashboard updates within seconds.
"""

from __future__ import annotations

from datetime import timedelta

from app.clock import utcnow

SCENARIOS: dict[str, dict] = {
    "escalate-stark": {
        "label": "Stark outage (LOW → HIGH)",
        "description": "Three escalating outage complaints flip a healthy account to high risk.",
        "events": [
            {"customer_external_id": "stark", "customer_name": "Stark Industries",
             "author": "happy@stark.com",
             "text": "Is anyone else seeing issues? Our dashboard is completely down right now."},
            {"customer_external_id": "stark", "customer_name": "Stark Industries",
             "author": "happy@stark.com",
             "text": "Still down on our end — this is impacting our production reporting."},
            {"customer_external_id": "stark", "customer_name": "Stark Industries",
             "author": "tony@stark.com",
             "text": "We need an urgent update — this has been down for 30 minutes now and it's blocking the team."},
        ],
    },
    "acme-new-complaint": {
        "label": "Acme: another login complaint",
        "description": "Adds one more login complaint to Acme — watch the mention count rise.",
        "events": [
            {"customer_external_id": "acme", "customer_name": "Acme Corp",
             "author": "dana@acme.com",
             "text": "Login is STILL broken, this is the fourth day. We need this fixed urgently."},
        ],
    },
    "globex-churn": {
        "label": "Globex hints at churn",
        "description": "Globex starts evaluating alternatives — pushes risk up with a churn signal.",
        "events": [
            {"customer_external_id": "globex", "customer_name": "Globex",
             "author": "mei@globex.com",
             "text": "Honestly if the billing isn't sorted this week we'll have to reconsider and look at alternatives."},
        ],
    },
    "umbrella-happy": {
        "label": "Umbrella: more praise (stays LOW)",
        "description": "Positive chatter that should NOT raise risk — demonstrates noise filtering.",
        "events": [
            {"customer_external_id": "umbrella", "customer_name": "Umbrella Co",
             "author": "alice@umbrella.co",
             "text": "Loving the new reports, great work team! 🎉"},
        ],
    },
    "wayne-stale-onboarding": {
        "label": "Wayne: stale onboarding (NEW → MEDIUM)",
        "description": "Creates a new account with an old onboarding blocker and no recent activity.",
        "events": [
            {"customer_external_id": "wayne", "customer_name": "Wayne Analytics",
             "plan": "growth", "segment": "mid-market", "author": "lucius@wayne.example",
             "days_ago": 18,
             "text": "We are starting onboarding, but the data import setup is blocked until credentials are configured."},
        ],
    },
}


def materialize_events(events: list[dict]) -> list[dict]:
    """Convert relative demo timestamps into absolute timestamps at run time."""
    now = utcnow()
    materialized: list[dict] = []
    for event in events:
        item = dict(event)
        days_ago = item.pop("days_ago", None)
        hours_ago = item.pop("hours_ago", None)
        if "ts" not in item and (days_ago is not None or hours_ago is not None):
            item["ts"] = (now - timedelta(days=days_ago or 0, hours=hours_ago or 0)).isoformat()
        materialized.append(item)
    return materialized
