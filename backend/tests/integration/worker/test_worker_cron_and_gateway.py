"""US2 + US3: cron leader lock, async notification dispatch and Gateway v2."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from fastapi import FastAPI
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.testclient import TestClient
from worker_app.cron_runner import WorkerCronCoordinator

from app.main import create_app
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
    SqlAlchemyAsyncInAppNotificationStore,
)
from app.shared.infrastructure.notification.channel import (
    ChannelDeliveryResult,
    ChannelType,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationPayload,
)
from app.shared.infrastructure.redis_client import (
    close_redis_client,
    create_redis_client,
)
from app.user.domain.entity import UserEntity, UserStatus


class _GoodChannel:
    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.DISCORD

    async def send(
        self, recipient: UserEntity, payload: NotificationPayload
    ) -> ChannelDeliveryResult:
        return ChannelDeliveryResult(
            channel=ChannelType.DISCORD, success=True, status="SENT"
        )


class _BrokenChannel:
    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.ZALO

    async def send(
        self, recipient: UserEntity, payload: NotificationPayload
    ) -> ChannelDeliveryResult:
        raise RuntimeError("zalo down")


def _recipient() -> UserEntity:
    return UserEntity(
        id=1,
        name="Recipient",
        email="recipient@example.com",
        timezone="Asia/Ho_Chi_Minh",
        status=UserStatus.ACTIVE,
        role_names=[],
    )


def _payload() -> NotificationPayload:
    return NotificationPayload(
        user_id=1,
        title="Phase 2",
        content="Async notification",
        category=NotificationCategory.SYSTEM,
    )


@pytest.mark.asyncio
async def test_async_dispatcher_persists_in_app_and_isolates_faults(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    dispatcher = AsyncNotificationDispatcher(
        in_app_store=SqlAlchemyAsyncInAppNotificationStore(async_session_factory),
        channels=[_GoodChannel(), _BrokenChannel()],
    )

    results = await dispatcher.dispatch(_recipient(), _payload())

    assert results[ChannelType.IN_APP.value].success is True
    assert results[ChannelType.DISCORD.value].success is True
    assert results[ChannelType.ZALO.value].success is False
    assert "zalo down" in (results[ChannelType.ZALO.value].error_message or "")

    async with async_session_factory() as session:
        row = (
            await session.execute(
                text("SELECT title, content, is_read FROM notifications")
            )
        ).one()
    assert row.title == "Phase 2"
    assert row.content == "Async notification"
    assert row.is_read is False


@pytest.mark.asyncio
async def test_async_dispatcher_fails_when_in_app_store_is_broken(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    from app.shared.domain.exceptions import DomainError
    from app.shared.infrastructure.notification.async_dispatcher import (
        SqlAlchemyAsyncInAppNotificationStore as Store,
    )

    class _BrokenStore(Store):
        async def save(self, recipient, payload) -> None:  # type: ignore[no-untyped-def]
            raise RuntimeError("db down")

    dispatcher = AsyncNotificationDispatcher(
        in_app_store=_BrokenStore(async_session_factory), channels=[]
    )

    with pytest.raises(DomainError):
        await dispatcher.dispatch(_recipient(), _payload())


async def _redis_or_skip():
    client = create_redis_client()
    try:
        await client.ping()
    except Exception as exc:  # pragma: no cover - environment dependent
        await close_redis_client(client)
        pytest.skip(f"Redis server unavailable: {exc}")
    return client


async def _wait_until(predicate, limit_seconds: float = 3.0) -> bool:  # type: ignore[no-untyped-def]
    loop = asyncio.get_running_loop()
    deadline = loop.time() + limit_seconds
    while loop.time() < deadline:
        if predicate():
            return True
        await asyncio.sleep(0.02)
    return False


@pytest.mark.asyncio
async def test_only_one_worker_runs_cron_and_standby_takes_over() -> None:
    redis = await _redis_or_skip()
    lock_key = f"dut_ai:test:cron_leader:{uuid.uuid4().hex}"
    started: list[str] = []
    stopped: list[str] = []

    async def start_one(container) -> None:  # type: ignore[no-untyped-def]
        started.append("one")

    async def stop_one(container) -> None:  # type: ignore[no-untyped-def]
        stopped.append("one")

    async def start_two(container) -> None:  # type: ignore[no-untyped-def]
        started.append("two")

    async def stop_two(container) -> None:  # type: ignore[no-untyped-def]
        stopped.append("two")

    leader = WorkerCronCoordinator(
        redis,
        None,  # type: ignore[arg-type]
        lock_key=lock_key,
        heartbeat_interval=1.0,
        standby_poll_interval=0.05,
        start_jobs=start_one,
        stop_jobs=stop_one,
    )
    standby = WorkerCronCoordinator(
        redis,
        None,  # type: ignore[arg-type]
        lock_key=lock_key,
        heartbeat_interval=1.0,
        standby_poll_interval=0.05,
        start_jobs=start_two,
        stop_jobs=stop_two,
    )

    try:
        await leader.start()
        assert leader.is_leader is True

        await standby.start()
        assert standby.is_leader is False
        assert started == ["one"]

        await leader.stop()
        assert stopped == ["one"]

        assert await _wait_until(lambda: standby.is_leader)
        assert started == ["one", "two"]

        await standby.stop()
        assert stopped == ["one", "two"]
        assert standby.is_leader is False
    finally:
        await leader.stop()
        await standby.stop()
        await redis.delete(lock_key)
        await close_redis_client(redis)


class _LoginBody(BaseModel):
    username: str
    password: str
    age: int


def _build_gateway() -> FastAPI:
    app = create_app()

    @app.get("/_test/domain-error")
    async def _domain_error() -> None:
        raise EntityNotFoundError("Thiếu dữ liệu", details={"entity": "probe"})

    @app.post("/_test/login")
    async def _login(body: _LoginBody) -> dict[str, str]:
        return {"username": body.username}

    return app


def test_gateway_starts_without_scheduler_and_serves_health() -> None:
    app = _build_gateway()

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
    assert not hasattr(app.state, "scheduler_coordinator")


def test_gateway_maps_domain_error_envelope() -> None:
    app = _build_gateway()

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/_test/domain-error")

    assert response.status_code == 404
    body = response.json()
    assert body["is_success"] is False
    assert body["error_code"] == "ENTITY_NOT_FOUND"
    assert body["message"] == "Thiếu dữ liệu"
    assert body["details"] == {"entity": "probe"}


def test_gateway_redacts_sensitive_request_body_in_logs() -> None:
    app = _build_gateway()
    captured: list[str] = []

    def sink(message) -> None:  # type: ignore[no-untyped-def]
        captured.append(str(message))

    handler_id = logger.add(sink, level="ERROR")
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.post(
                "/_test/login",
                json={
                    "username": "user",
                    "password": "super-secret-password",
                    "age": "not-an-int",
                },
            )
    finally:
        logger.remove(handler_id)

    assert response.status_code == 422
    joined = "\n".join(captured)
    assert "***REDACTED***" in joined
    assert "super-secret-password" not in joined
