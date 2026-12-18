"""Pure ``AggregateRoot`` base entity for the new async core.

The aggregate keeps an internal queue of domain events raised by its own state
transitions. The queue is drained exactly once by the Unit of Work at commit
time so that no event can be published twice.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import PrivateAttr

from app.shared.domain.base_entity import BaseGenericEntity
from app.shared.domain.events import DomainEvent


class AggregateRoot[TId](BaseGenericEntity[TId]):
    """Base class for every transactional aggregate root.

    Adds optimistic-locking ``version`` and an internal pending-event buffer on
    top of :class:`BaseGenericEntity`. Stays free of ``fastapi`` and
    ``sqlalchemy`` so the domain layer remains transport/persistence agnostic.
    """

    version: int = 1

    _pending_events: list[DomainEvent] = PrivateAttr(default_factory=list)

    def record_event(self, event: DomainEvent) -> None:
        """Record one immutable domain event raised by this aggregate."""
        self._pending_events.append(event)

    def pull_events(self) -> list[DomainEvent]:
        """Return and clear every pending event (prevents duplicate publish)."""
        events = list(self._pending_events)
        self._pending_events.clear()
        return events

    def bump_version(self) -> None:
        """Increment the optimistic-locking version and refresh ``updated_at``."""
        self.version += 1
        self.updated_at = datetime.now(UTC)


__all__ = ["AggregateRoot"]
