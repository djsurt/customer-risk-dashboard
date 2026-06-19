"""Application service: run the (blocking) pipeline off the event loop, then
broadcast an SSE update so connected dashboards refresh within seconds."""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool
from sqlmodel import Session

from app.bus import bus
from app.db import engine
from app.pipeline.run import ingest


def _ingest_sync(items: list[dict]) -> list[int]:
    with Session(engine) as session:
        return ingest(session, items)


async def ingest_and_notify(items: list[dict]) -> list[int]:
    affected = await run_in_threadpool(_ingest_sync, items)
    bus.publish({"type": "health.updated", "customer_ids": affected})
    return affected
