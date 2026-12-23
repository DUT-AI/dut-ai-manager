"""SQLAlchemy implementation of the explicit :class:`AsyncUnitOfWork`."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.events import DomainEvent
from app.shared.domain.exceptions import ValidationDomainError
from app.shared.domain.outbox import OutboxEventRecord
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.outbox_model import build_outbox_record
from app.shared.infrastructure.outbox_repository import AsyncOutboxRepository


class SqlAlchemyAsyncUnitOfWork(AsyncUnitOfWork):
    """One explicit atomic write transaction owned by the caller."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        session: AsyncSession | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._external_session = session
        self._owns_session = session is None
        self._session: AsyncSession | None = None
        self._outbox: AsyncOutboxRepository | None = None
        self._tracked: list[tuple[AggregateRoot, str]] = []
        self._staged: list[OutboxEventRecord] = []
        self._committed = False
        self._depth = 0
        self._depth_committed: list[bool] = []

    @property
    def session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError("Unit of Work has not been entered yet")
        return self._session

    async def __aenter__(self) -> SqlAlchemyAsyncUnitOfWork:
        self._depth += 1
        if self._depth == 1:
            if self._external_session is not None:
                self._session = self._external_session
                self._owns_session = False
            else:
                self._session = self._session_factory()
                self._owns_session = True
            self._outbox = AsyncOutboxRepository(self._session)
            self._tracked.clear()
            self._staged.clear()
            self._committed = False
            self._depth_committed = [False]
        elif self._session is None:
            raise RuntimeError("Unit of Work has not been entered yet")
        else:
            if self._outbox is None:
                self._outbox = AsyncOutboxRepository(self._session)
            self._depth_committed.append(False)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> None:
        try:
            committed = (
                self._depth_committed.pop()
                if self._depth_committed
                else self._committed
            )
            if exc_type is not None or not committed:
                await self.rollback()
        finally:
            self._depth -= 1
            if self._depth == 0:
                if self._owns_session and self._session is not None:
                    await self._session.close()
                if self._owns_session:
                    self._session = None
                self._outbox = None
                self._tracked.clear()
                self._staged.clear()
                self._depth_committed.clear()

    def track(self, aggregate: AggregateRoot, *, aggregate_type: str) -> None:
        self._tracked.append((aggregate, aggregate_type))

    def stage_event(
        self,
        event: DomainEvent,
        *,
        aggregate_type: str,
        aggregate_id: str,
        available_at: datetime | None = None,
    ) -> None:
        self._staged.append(
            build_outbox_record(
                event,
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
                available_at=available_at,
            )
        )

    async def flush(self) -> None:
        await self.session.flush()

    async def commit(self) -> None:
        if self._outbox is None:
            raise RuntimeError("Unit of Work has not been entered yet")

        if self._depth > 1:
            await self.session.flush()
            if self._depth_committed:
                self._depth_committed[-1] = True
            return

        records = list(self._staged)
        for aggregate, aggregate_type in self._tracked:
            if aggregate.id is None:
                raise ValidationDomainError(
                    "Aggregate phải có ID trước khi commit",
                    details={"aggregate_type": aggregate_type},
                )
            for event in aggregate.pull_events():
                records.append(
                    build_outbox_record(
                        event,
                        aggregate_type=aggregate_type,
                        aggregate_id=str(aggregate.id),
                    )
                )

        try:
            if records:
                await self._outbox.add_events(records)
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        self._committed = True
        if self._depth_committed:
            self._depth_committed[-1] = True
        self._tracked.clear()
        self._staged.clear()

    async def rollback(self) -> None:
        if self._session is not None:
            await self._session.rollback()
        self._committed = False
        self._tracked.clear()
        self._staged.clear()


__all__ = ["SqlAlchemyAsyncUnitOfWork"]
