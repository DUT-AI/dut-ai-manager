"""Async in-process SSE broker for real-time attendance updates.

Replaces the legacy static EventBus + shared mutable broadcaster with an
application-owned, asyncio-native broker.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass


@dataclass(frozen=True)
class SseEvent:
    event_type: str
    meeting_id: int
    user_id: int
    occurred_at: str

    def to_payload(self) -> dict[str, object]:
        return {
            "type": self.event_type,
            "meeting_id": self.meeting_id,
            "user_id": self.user_id,
            "timestamp": self.occurred_at,
        }


class SseBroker:
    """Fan-out attendance events to every connected SSE subscriber."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[str]] = set()

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    async def subscribe(self) -> AsyncGenerator[str, None]:
        queue: asyncio.Queue[str] = asyncio.Queue()
        self._subscribers.add(queue)
        try:
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"data: {message}\n\n"
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            self._subscribers.discard(queue)

    async def publish(self, event: SseEvent) -> None:
        if not self._subscribers:
            return
        message = json.dumps(event.to_payload(), ensure_ascii=False)
        for queue in tuple(self._subscribers):
            queue.put_nowait(message)

    async def broadcast_event(
        self,
        *,
        event_type: str,
        meeting_id: int,
        user_id: int,
        occurred_at: str,
    ) -> None:
        await self.publish(
            SseEvent(
                event_type=event_type,
                meeting_id=meeting_id,
                user_id=user_id,
                occurred_at=occurred_at,
            )
        )


__all__ = ["SseBroker", "SseEvent"]
