"""Outbox event handler protocol and registry.

Handlers are resolved from a Dishka ``Scope.REQUEST`` container, one fresh
request scope per claimed outbox event, so every handler gets an isolated
``AsyncSession`` and can never share state with another event.
"""

from __future__ import annotations

from typing import Protocol

from app.shared.domain.outbox import OutboxEventRecord


class OutboxEventHandler(Protocol):
    """Async handler for one immutable outbox event."""

    async def handle(self, event: OutboxEventRecord) -> None: ...


class OutboxHandlerRegistry:
    """Map stable ``event_type`` values to their async handler classes."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[type[OutboxEventHandler]]] = {}

    def register(
        self, event_type: str, handler_cls: type[OutboxEventHandler]
    ) -> None:
        """Register ``handler_cls`` for ``event_type`` (idempotent)."""
        handlers = self._handlers.setdefault(event_type, [])
        if handler_cls not in handlers:
            handlers.append(handler_cls)

    def get_handlers(
        self, event_type: str
    ) -> tuple[type[OutboxEventHandler], ...]:
        """Return every handler registered for ``event_type``."""
        return tuple(self._handlers.get(event_type, ()))

    def clear(self) -> None:
        """Remove every registered handler (test isolation helper)."""
        self._handlers.clear()


__all__ = ["OutboxEventHandler", "OutboxHandlerRegistry"]
