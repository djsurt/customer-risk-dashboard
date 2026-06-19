from __future__ import annotations

from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.service import ingest_and_notify

router = APIRouter(tags=["events"])


class EventIn(BaseModel):
    customer_external_id: str
    customer_name: Optional[str] = None
    text: str
    author: str = ""
    kind: str = "message"
    ts: Optional[str] = None  # ISO 8601; defaults to now
    plan: Optional[str] = None
    segment: Optional[str] = None


class EventsIn(BaseModel):
    events: list[EventIn]


@router.post("/events")
async def post_events(payload: EventsIn) -> dict:
    items = [e.model_dump(exclude_none=True) for e in payload.events]
    affected = await ingest_and_notify(items)
    return {"ok": True, "affected": affected, "ingested": len(items)}
