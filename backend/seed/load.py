"""Seed the database with the baseline customer dataset.

Run with:  uv run python -m seed.load        (or `make seed`)

Relative offsets (days_ago / hours_ago) are converted to absolute timestamps at
seed time so "no activity in N days" signals stay fresh whenever you re-seed.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from sqlmodel import Session, delete

from app.clock import utcnow
from app.db import engine, init_db
from app.models import Customer, CustomerHealth, Event, Issue
from app.pipeline.run import ingest

SEED_FILE = Path(__file__).parent / "customers.json"


def _reset(session: Session) -> None:
    for model in (CustomerHealth, Event, Issue, Customer):
        session.exec(delete(model))
    session.commit()


def load(verbose: bool = True) -> None:
    init_db()
    now = utcnow()
    data = json.loads(SEED_FILE.read_text())

    items: list[dict] = []
    for c in data["customers"]:
        for ev in c["events"]:
            ts = now - timedelta(days=ev.get("days_ago", 0), hours=ev.get("hours_ago", 0))
            items.append({
                "customer_external_id": c["external_id"],
                "customer_name": c["name"],
                "plan": c.get("plan", "growth"),
                "segment": c.get("segment", "smb"),
                "author": ev.get("author", ""),
                "text": ev["text"],
                "kind": ev.get("kind", "message"),
                "ts": ts.isoformat(),
            })

    # Keep chronological order so issue first_seen/last_seen are correct.
    items.sort(key=lambda i: i["ts"])

    with Session(engine) as session:
        _reset(session)
        affected = ingest(session, items, now=now)

    if verbose:
        print(f"Seeded {len(data['customers'])} customers, {len(items)} events. "
              f"Recomputed health for customer ids: {affected}")


if __name__ == "__main__":
    load()
