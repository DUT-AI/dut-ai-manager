"""US2: Outbox retry/replay recovery and Redis cron leader failover."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from worker_app.container import build_container
from worker_app.cron_runner import WorkerCronCoordinator
from worker_app.outbox_relay import OutboxRelayRunner
from worker_app.registry import OutboxHandlerRegistry
from worker_app.replay_cli import run as replay_run

from app.auth.contracts import AccountCreatedEvent
from app.shared.domain.outbox import OutboxEventRecord, OutboxStatus
from app.shared.infrastructure.outbox_model import (
    OutboxEventModel,
    build_outbox_record,
)
from app.shared.infrastructure.redis_client import (
    close_redis_client,
    create_redis_client,
)
from app.shared.providers import InfrastructureProvider


class DiscordOutboxHandler:
    """Test handler simulating Discord delivery during an outage."""

    def __init__(self) -> None:
        self.discord_available = False
        self.deliveries: list[UUID] = []

    async def handle(self, record: OutboxEventRecord) -> None:
        if not self.discord_available:
            raise ConnectionError("Discord connection refused")
        self.deliveries.append(record.id)


class DiscordHandlerProvider(Provider):
    def __init__(self, handler: DiscordOutboxHandler) -> None:
        super().__init__()
        self._handler = handler

    @provide(scope=Scope.APP)
    def discord_handler(self) -> DiscordOutboxHandler:
        return self._handler


def _seed_account_created_event(
    session_factory, *, max_retries: int = 3
) -> UUID:
    record = build_outbox_record(
        AccountCreatedEvent(
            user_id=1,
            email="phase7.outage@example.com",
            temporary_password="TempPass123!",
        ),
        aggregate_type="auth",
        aggregate_id="1",
        max_retries=max_retries,
    )
    with session_factory() as session:
        session.add(OutboxEventModel.from_record(record))
        session.commit()
    return record.id


def _registry() -> OutboxHandlerRegistry:
    registry = OutboxHandlerRegistry()
    registry.register("auth.account_created.v1", DiscordOutboxHandler)
    return registry


async def _wait_until(
    predicate: Callable[[], bool], limit_seconds: float = 5.0
) -> bool:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + limit_seconds
    while loop.time() < deadline:
        if predicate():
            return True
        await asyncio.sleep(0.02)
    return False


def test_outbox_retries_discord_outage_then_recovers_exactly_once(
    isolated_database, sync_session_factory
) -> None:
    handler = DiscordOutboxHandler()
    registry = _registry()
    event_id = _seed_account_created_event(
        sync_session_factory, max_retries=3
    )

    async def _run():
        container = make_async_container(
            InfrastructureProvider(), DiscordHandlerProvider(handler)
        )
        try:
            session_factory = await container.get(
                async_sessionmaker[AsyncSession]
            )
            runner = OutboxRelayRunner(
                container=container,
                registry=registry,
                session_factory=session_factory,
                batch_size=100,
                base_retry_seconds=10,
                max_backoff_seconds=3600,
            )

            handler.discord_available = False
            first = await runner.run_once()
            async with session_factory() as session:
                model = await session.get(OutboxEventModel, event_id)
                assert model is not None
                snapshot_one = model.to_record()
                delay_one = snapshot_one.available_at - datetime.now(UTC)
                model.available_at = datetime.now(UTC)
                await session.commit()

            second = await runner.run_once()
            async with session_factory() as session:
                model = await session.get(OutboxEventModel, event_id)
                assert model is not None
                snapshot_two = model.to_record()
                delay_two = snapshot_two.available_at - datetime.now(UTC)
                model.available_at = datetime.now(UTC)
                await session.commit()

            handler.discord_available = True
            third = await runner.run_once()
            async with session_factory() as session:
                model = await session.get(OutboxEventModel, event_id)
                assert model is not None
                snapshot_three = model.to_record()

            return (
                first,
                second,
                third,
                delay_one,
                delay_two,
                snapshot_one,
                snapshot_two,
                snapshot_three,
            )
        finally:
            await container.close()

    (
        first,
        second,
        third,
        delay_one,
        delay_two,
        snapshot_one,
        snapshot_two,
        snapshot_three,
    ) = asyncio.run(_run())

    assert first == 1
    assert second == 1
    assert third == 1
    assert snapshot_one.status == OutboxStatus.PENDING
    assert snapshot_one.retry_count == 1
    assert snapshot_one.last_error == "Discord connection refused"
    assert timedelta(seconds=9) <= delay_one <= timedelta(seconds=12)
    assert snapshot_two.status == OutboxStatus.PENDING
    assert snapshot_two.retry_count == 2
    assert snapshot_two.last_error == "Discord connection refused"
    assert timedelta(seconds=19) <= delay_two <= timedelta(seconds=22)
    assert snapshot_three.status == OutboxStatus.COMPLETED
    assert snapshot_three.retry_count == 2
    assert snapshot_three.last_error is None
    assert snapshot_three.processed_at is not None
    assert handler.deliveries == [event_id]


def test_dead_letter_event_replay_succeeds_and_delivers_once(
    isolated_database, sync_session_factory
) -> None:
    handler = DiscordOutboxHandler()
    registry = _registry()
    event_id = _seed_account_created_event(
        sync_session_factory, max_retries=2
    )

    async def _run():
        container = make_async_container(
            InfrastructureProvider(), DiscordHandlerProvider(handler)
        )
        try:
            session_factory = await container.get(
                async_sessionmaker[AsyncSession]
            )
            runner = OutboxRelayRunner(
                container=container,
                registry=registry,
                session_factory=session_factory,
                batch_size=100,
                base_retry_seconds=0,
                max_backoff_seconds=0,
            )

            handler.discord_available = False
            first = await runner.run_once()
            async with session_factory() as session:
                model = await session.get(OutboxEventModel, event_id)
                assert model is not None
                snapshot_one = model.to_record()

            second = await runner.run_once()
            async with session_factory() as session:
                model = await session.get(OutboxEventModel, event_id)
                assert model is not None
                snapshot_two = model.to_record()

            replayed = await replay_run(str(event_id), False, None)
            async with session_factory() as session:
                model = await session.get(OutboxEventModel, event_id)
                assert model is not None
                snapshot_replayed = model.to_record()

            handler.discord_available = True
            third = await runner.run_once()
            async with session_factory() as session:
                model = await session.get(OutboxEventModel, event_id)
                assert model is not None
                snapshot_three = model.to_record()

            return (
                first,
                second,
                replayed,
                third,
                snapshot_one,
                snapshot_two,
                snapshot_replayed,
                snapshot_three,
            )
        finally:
            await container.close()

    (
        first,
        second,
        replayed,
        third,
        snapshot_one,
        snapshot_two,
        snapshot_replayed,
        snapshot_three,
    ) = asyncio.run(_run())

    assert first == 1
    assert second == 1
    assert snapshot_one.status == OutboxStatus.PENDING
    assert snapshot_one.retry_count == 1
    assert snapshot_two.status == OutboxStatus.DEAD_LETTER
    assert snapshot_two.retry_count == 2
    assert replayed == 1
    assert snapshot_replayed.status == OutboxStatus.PENDING
    assert snapshot_replayed.retry_count == 0
    assert snapshot_replayed.last_error is None
    assert third == 1
    assert snapshot_three.status == OutboxStatus.COMPLETED
    assert snapshot_three.last_error is None
    assert handler.deliveries == [event_id]


def test_redis_leader_failover_for_worker_cron_coordinator(
    isolated_database,
) -> None:
    async def _run():
        lock_key = f"dut_ai:test:cron_leader:{uuid.uuid4().hex}"
        leader_redis = create_redis_client()
        standby_redis = create_redis_client()
        container = await build_container()
        started: list[str] = []
        stopped: list[str] = []

        async def start_one(c: AsyncContainer) -> None:
            started.append("one")

        async def stop_one(c: AsyncContainer) -> None:
            stopped.append("one")

        async def start_two(c: AsyncContainer) -> None:
            started.append("two")

        async def stop_two(c: AsyncContainer) -> None:
            stopped.append("two")

        leader = WorkerCronCoordinator(
            leader_redis,
            container,
            lock_key=lock_key,
            lock_ttl=1,
            heartbeat_interval=1.0,
            standby_poll_interval=1.0,
            start_jobs=start_one,
            stop_jobs=stop_one,
        )
        standby = WorkerCronCoordinator(
            standby_redis,
            container,
            lock_key=lock_key,
            lock_ttl=1,
            heartbeat_interval=1.0,
            standby_poll_interval=1.0,
            start_jobs=start_two,
            stop_jobs=stop_two,
        )

        try:
            assert await leader_redis.ping() is True
            assert await standby_redis.ping() is True

            await leader.start()
            assert leader.is_leader is True
            assert started == ["one"]

            await standby.start()
            assert standby.is_leader is False
            assert started == ["one"]

            # Simulate the leader losing its Redis connection and lock.
            await close_redis_client(leader_redis)
            await standby_redis.delete(lock_key)

            assert await _wait_until(
                lambda: standby.is_leader and not leader.is_leader
            )
            assert leader.is_leader is False
            assert standby.is_leader is True
            assert started == ["one", "two"]
            assert stopped == ["one"]

            await standby.stop()
            assert standby.is_leader is False
            assert stopped == ["one", "two"]

            await leader.stop()
            assert stopped == ["one", "two"]
        finally:
            await leader.stop()
            await standby.stop()
            await standby_redis.delete(lock_key)
            await close_redis_client(leader_redis)
            await close_redis_client(standby_redis)
            await container.close()

    asyncio.run(_run())


__all__ = [
    "test_dead_letter_event_replay_succeeds_and_delivers_once",
    "test_outbox_retries_discord_outage_then_recovers_exactly_once",
    "test_redis_leader_failover_for_worker_cron_coordinator",
]
