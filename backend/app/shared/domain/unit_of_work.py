"""Explicit asynchronous Unit of Work protocol (framework-free).

Concrete adapters live in ``app.shared.infrastructure.unit_of_work``. The
protocol deliberately depends only on pure domain primitives so application use
cases can be typed against it without importing SQLAlchemy.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.events import DomainEvent


class AsyncUnitOfWork(Protocol):
    """Boundary of one atomic write transaction."""

    async def __aenter__(self) -> AsyncUnitOfWork: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> None: ...

    def track(self, aggregate: AggregateRoot, *, aggregate_type: str) -> None:
        """Track an aggregate whose pending events must be flushed on commit."""
        ...

    def stage_event(
        self,
        event: DomainEvent,
        *,
        aggregate_type: str,
        aggregate_id: str,
        available_at: datetime | None = None,
    ) -> None:
        """Stage a standalone integration event for atomic outbox insertion."""
        ...

    async def flush(self) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


__all__ = ["AsyncUnitOfWork"]
