from __future__ import annotations

import json

from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse

from app.bus import bus

router = APIRouter(tags=["stream"])


@router.get("/stream")
async def stream(request: Request) -> EventSourceResponse:
    """Server-Sent Events: pushes a `health.updated` message whenever ingestion
    recomputes risk, so the dashboard refetches within ~1s (no polling)."""

    async def event_generator():
        yield {"event": "ping", "data": "connected"}
        async for message in bus.subscribe():
            if await request.is_disconnected():
                break
            yield {"event": "update", "data": json.dumps(message)}

    return EventSourceResponse(event_generator())
