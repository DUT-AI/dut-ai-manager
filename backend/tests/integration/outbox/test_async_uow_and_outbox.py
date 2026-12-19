"""US1 + US2: explicit async UoW, transactional outbox and relay concurrency."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
import pytest_asyncio
from dishka import Provider, Scope, make_async_container, provide
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from worker_app.outbox_relay import OutboxRelayRunner
from worker_app.registry import OutboxHandlerRegistry

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.events import DomainEvent
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    InvalidStateTransitionError,
)
from app.shared.domain.outbox import OutboxEventRecord, OutboxStatus
from app.shared.domain.uuid_utils import uuid7
from app.shared.infrastructure.outbox_model import (
    build_outbox_record,
    resolve_event_type,
)
from app.shared.infrastructure.outbox_repository import AsyncOutboxRepository
from app.shared.infrastructure.unit_of_work import SqlAlchemyAsyncUnitOfWork


class ProbeCreatedEvent(DomainEvent):
    label: str


class ProbeAggregate(AggregateRoot[UUID]):
    label: str


class RecordingHandler:
    """Handler shared by every event; records ids and can be told to fail."""

    def __init__(self) -> None:
        self.calls: list[UUID] = []
        self.fail = False

    async def handle(self, event: OutboxEventRecord) -> None:
        if self.fail:
            raise RuntimeError("handler boom")
        self.calls.append(event.id)


class RelayTestProvider(Provider):
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        handler: RecordingHandler,
    ) -> None:
        super().__init__()
        self._session_factory = session_factory
        self._handler = handler

    @provide(scope=Scope.APP)
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory

    @provide(scope=Scope.REQUEST)
    async def session(
        self, factory: async_sessionmaker[AsyncSession]
    ) -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    @provide(scope=Scope.REQUEST)
    def outbox_repository(self, session: AsyncSession) -> AsyncOutboxRepository:
        return AsyncOutboxRepository(session)

    @provide(scope=Scope.APP)
    def handler(self) -> RecordingHandler:
        return self._handler


def _probe(label: str) -> ProbeAggregate:
    aggregate = ProbeAggregate(id=uuid7(), label=label)
    aggregate.record_event(ProbeCreatedEvent(label=label))
    return aggregate


async def _count(factory: async_sessionmaker[AsyncSession], table: str) -> int:
    async with factory() as session:
        result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
        return int(result.scalar_one())


async def _load_event(
    factory: async_sessionmaker[AsyncSession], event_id: UUID
) -> OutboxEventRecord:
    async with factory() as session:
        repository = AsyncOutboxRepository(session)
        model = await repository._get_model(event_id)  # noqa: SLF001
        return model.to_record()


PROBE_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS uow_atomic_probe (
    id SERIAL PRIMARY KEY,
    label VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""


@pytest_asyncio.fixture
async def session_factory(
    async_engine: AsyncEngine,
    async_session_factory: async_sessionmaker[AsyncSession],
) -> async_sessionmaker[AsyncSession]:
    async with async_engine.begin() as connection:
        await connection.execute(text(PROBE_TABLE_DDL))
    return async_session_factory


@pytest.mark.asyncio
async def test_uow_commits_entity_and_outbox_atomically(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    aggregate = _probe("atomic")

    async with SqlAlchemyAsyncUnitOfWork(session_factory) as uow:
        await uow.session.execute(
            text("INSERT INTO uow_atomic_probe (label) VALUES (:label)"),
            {"label": "atomic"},
        )
        uow.track(aggregate, aggregate_type="probe")
        await uow.commit()

    assert await _count(session_factory, "uow_atomic_probe") == 1
    assert await _count(session_factory, "outbox_events") == 1

    async with session_factory() as session:
        row = (
            await session.execute(
                text(
                    "SELECT event_type, aggregate_type, aggregate_id, status "
                    "FROM outbox_events"
                )
            )
        ).one()
    assert row.event_type == resolve_event_type(
        ProbeCreatedEvent(label="atomic"), aggregate_type="probe"
    )
    assert row.aggregate_type == "probe"
    assert row.aggregate_id == str(aggregate.id)
    assert row.status == OutboxStatus.PENDING.value


@pytest.mark.asyncio
async def test_uow_rolls_back_entity_and_outbox_on_runtime_error(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    aggregate = _probe("rollback")

    with pytest.raises(RuntimeError, match="boom"):
        async with SqlAlchemyAsyncUnitOfWork(session_factory) as uow:
            await uow.session.execute(
                text("INSERT INTO uow_atomic_probe (label) VALUES (:label)"),
                {"label": "rollback"},
            )
            uow.track(aggregate, aggregate_type="probe")
            raise RuntimeError("boom")

    assert await _count(session_factory, "uow_atomic_probe") == 0
    assert await _count(session_factory, "outbox_events") == 0


@pytest.mark.asyncio
async def test_uow_rolls_back_when_commit_is_never_called(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    aggregate = _probe("no-commit")

    async with SqlAlchemyAsyncUnitOfWork(session_factory) as uow:
        await uow.session.execute(
            text("INSERT INTO uow_atomic_probe (label) VALUES (:label)"),
            {"label": "no-commit"},
        )
        uow.track(aggregate, aggregate_type="probe")

    assert await _count(session_factory, "uow_atomic_probe") == 0
    assert await _count(session_factory, "outbox_events") == 0


@pytest.mark.asyncio
async def test_uow_stages_standalone_event_atomically(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with SqlAlchemyAsyncUnitOfWork(session_factory) as uow:
        await uow.session.execute(
            text("INSERT INTO uow_atomic_probe (label) VALUES (:label)"),
            {"label": "staged"},
        )
        uow.stage_event(
            ProbeCreatedEvent(label="staged"),
            aggregate_type="probe",
            aggregate_id="42",
        )
        await uow.commit()

    assert await _count(session_factory, "phase2_atomic_probe") == 1
    async with session_factory() as session:
        aggregate_id = (
            await session.execute(text("SELECT aggregate_id FROM outbox_events"))
        ).scalar_one()
    assert aggregate_id == "42"


@pytest.mark.asyncio
async def test_two_relay_runners_process_each_event_exactly_once(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    handler = RecordingHandler()
    registry = OutboxHandlerRegistry()
    registry.register("probe.probe_created.v1", RecordingHandler)

    container = make_async_container(RelayTestProvider(session_factory, handler))

    records = [
        build_outbox_record(
            ProbeCreatedEvent(label=f"e{index}"),
            aggregate_type="probe",
            aggregate_id=str(index),
        )
        for index in range(10)
    ]
    async with session_factory() as session:
        await AsyncOutboxRepository(session).add_events(records)
        await session.commit()

    runner_one = OutboxRelayRunner(
        container=container,
        registry=registry,
        session_factory=session_factory,
        base_retry_seconds=0,
        max_backoff_seconds=0,
    )
    runner_two = OutboxRelayRunner(
        container=container,
        registry=registry,
        session_factory=session_factory,
        base_retry_seconds=0,
        max_backoff_seconds=0,
    )

    try:
        await asyncio.gather(
            runner_one.run_once(batch_size=10),
            runner_two.run_once(batch_size=10),
        )
    finally:
        await container.close()

    assert len(handler.calls) == 10
    assert len(set(handler.calls)) == 10
    async with session_factory() as session:
        statuses = (
            await session.execute(text("SELECT status FROM outbox_events"))
        ).scalars().all()
    assert statuses == [OutboxStatus.COMPLETED.value] * 10


@pytest.mark.asyncio
async def test_exponential_backoff_then_dead_letter_then_replay(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    record = build_outbox_record(
        ProbeCreatedEvent(label="backoff"),
        aggregate_type="probe",
        aggregate_id="1",
        max_retries=3,
    )
    async with session_factory() as session:
        repository = AsyncOutboxRepository(session)
        await repository.add_events([record])
        await session.commit()

    for expected_retry, expected_delay in ((1, 10), (2, 20)):
        before = datetime.now(UTC)
        async with session_factory() as session:
            status = await AsyncOutboxRepository(
                session
            ).mark_retry_or_dead_letter(
                record.id,
                "handler boom",
                base_delay_seconds=10,
                max_backoff_seconds=3600,
            )
        stored = await _load_event(session_factory, record.id)
        assert status == OutboxStatus.PENDING
        assert stored.retry_count == expected_retry
        assert stored.last_error == "handler boom"
        delay = stored.available_at - before
        assert timedelta(seconds=expected_delay - 1) <= delay <= timedelta(
            seconds=expected_delay + 2
        )

    async with session_factory() as session:
        status = await AsyncOutboxRepository(session).mark_retry_or_dead_letter(
            record.id,
            "handler boom",
            base_delay_seconds=10,
            max_backoff_seconds=3600,
        )
    assert status == OutboxStatus.DEAD_LETTER
    dead = await _load_event(session_factory, record.id)
    assert dead.status == OutboxStatus.DEAD_LETTER
    assert dead.retry_count == 3

    async with session_factory() as session:
        replayed = await AsyncOutboxRepository(session).replay_dead_letter(record.id)
    assert replayed.status == OutboxStatus.PENDING
    assert replayed.retry_count == 0
    assert replayed.last_error is None

    async with session_factory() as session:
        await AsyncOutboxRepository(session).mark_completed(record.id)
    with pytest.raises(InvalidStateTransitionError):
        async with session_factory() as session:
            await AsyncOutboxRepository(session).replay_dead_letter(record.id)


@pytest.mark.asyncio
async def test_replay_unknown_event_raises_not_found(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    with pytest.raises(EntityNotFoundError):
        async with session_factory() as session:
            await AsyncOutboxRepository(session).replay_dead_letter(uuid7())


@pytest.mark.asyncio
async def test_relay_retries_dead_letter_replays_then_completes(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    handler = RecordingHandler()
    handler.fail = True
    registry = OutboxHandlerRegistry()
    registry.register("probe.probe_created.v1", RecordingHandler)
    container = make_async_container(RelayTestProvider(session_factory, handler))

    record = build_outbox_record(
        ProbeCreatedEvent(label="relay"),
        aggregate_type="probe",
        aggregate_id="7",
        max_retries=1,
    )
    async with session_factory() as session:
        await AsyncOutboxRepository(session).add_events([record])
        await session.commit()

    runner = OutboxRelayRunner(
        container=container,
        registry=registry,
        session_factory=session_factory,
        base_retry_seconds=0,
        max_backoff_seconds=0,
    )

    try:
        assert await runner.run_once() == 1
        dead = await _load_event(session_factory, record.id)
        assert dead.status == OutboxStatus.DEAD_LETTER
        assert handler.calls == []

        handler.fail = False
        async with session_factory() as session:
            await AsyncOutboxRepository(session).replay_dead_letter(record.id)

        assert await runner.run_once() == 1
        completed = await _load_event(session_factory, record.id)
        assert completed.status == OutboxStatus.COMPLETED
        assert handler.calls == [record.id]
    finally:
        await container.close()
