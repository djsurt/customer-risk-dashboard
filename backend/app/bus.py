"""Minimal in-process pub/sub for Server-Sent Events.

publish() is synchronous and called from the request's async context after the
(threadpooled) pipeline finishes, so no cross-thread coordination is needed.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator


class Broadcaster:
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue] = set()

    async def subscribe(self) -> AsyncIterator[dict]:
        q: asyncio.Queue = asyncio.Queue()
        self._subs.add(q)
        try:
            while True:
                yield await q.get()
        finally:
            self._subs.discard(q)

    def publish(self, message: dict) -> None:
        for q in list(self._subs):
            q.put_nowait(message)


bus = Broadcaster()
