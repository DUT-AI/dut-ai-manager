"""In-memory ``AsyncUnitOfWork`` test double.

The production code depends on the ``app.shared.domain.unit_of_work.AsyncUnitOfWork``
protocol, so unit tests need a double that behaves like the SQL adapter without a
database. This fake records every tracked aggregate, every staged event and the
commit/rollback order so tests can assert on the transaction outcome.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.events import DomainEvent


class FakeAsyncUnitOfWork:
    """Records ``track`` / ``stage_event`` calls and mimics a transaction."""

    def __init__(self) -> None:
        self.tracked: list[tuple[AggregateRoot, str, list[DomainEvent]]] = []
        self.staged: list[dict[str, Any]] = []
        self.commits = 0
        self.rollbacks = 0
        self.flushes = 0
        self.entered = 0
        self.exited: list[tuple[type[BaseException] | None, BaseException | None]] = []

    async def __aenter__(self) -> FakeAsyncUnitOfWork:
        self.entered += 1
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> None:
        self.exited.append((exc_type, exc))

    def track(self, aggregate: AggregateRoot, *, aggregate_type: str) -> None:
        snapshot = list(getattr(aggregate, "_pending_events", ()))
        self.tracked.append((aggregate, aggregate_type, snapshot))

    def stage_event(
        self,
        event: DomainEvent,
        *,
        aggregate_type: str,
        aggregate_id: str,
        available_at: datetime | None = None,
    ) -> None:
        self.staged.append(
            {
                "event": event,
                "aggregate_type": aggregate_type,
                "aggregate_id": aggregate_id,
                "available_at": available_at,
            }
        )

    async def flush(self) -> None:
        self.flushes += 1

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1

    # --- test helpers -----------------------------------------------------

    @property
    def tracked_events(self) -> list[DomainEvent]:
        """Pending events captured when each aggregate was tracked."""
        events: list[DomainEvent] = []
        for _, _, snapshot in self.tracked:
            events.extend(snapshot)
        return events

    @property
    def tracked_types(self) -> list[str]:
        return [aggregate_type for _, aggregate_type, _ in self.tracked]

    @property
    def staged_events(self) -> list[DomainEvent]:
        return [entry["event"] for entry in self.staged]

    def all_events(self) -> list[DomainEvent]:
        """Tracked aggregate events plus standalone staged events."""
        return [*self.tracked_events, *self.staged_events]

    def events_of(self, event_type: type[Any]) -> list[Any]:
        return [event for event in self.all_events() if isinstance(event, event_type)]


@pytest.fixture
def fake_uow() -> FakeAsyncUnitOfWork:
    """Provide a fresh :class:`FakeAsyncUnitOfWork` per test."""
    return FakeAsyncUnitOfWork()


__all__ = ["FakeAsyncUnitOfWork", "fake_uow"]
