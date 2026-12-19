"""Dishka providers for the Phase 2 asynchronous core.

Only transport-agnostic infrastructure is registered here. Business module
providers are intentionally re-attached progressively in Phases 3-6.
"""

from __future__ import annotations

from collections.abc import AsyncIterable

from dishka import Provider, Scope, provide
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.shared.domain.job_queue import JobQueuePort
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.arq_job_queue import ArqJobQueueAdapter
from app.shared.infrastructure.discord_service import DiscordService
from app.shared.infrastructure.email_service import EmailService
from app.shared.infrastructure.minio_service import MinioService
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
    SqlAlchemyAsyncInAppNotificationStore,
)
from app.shared.infrastructure.notification.discord_channel import (
    DiscordNotificationChannel,
)
from app.shared.infrastructure.notification.zalo_channel import ZaloNotificationChannel
from app.shared.infrastructure.outbox_repository import AsyncOutboxRepository
from app.shared.infrastructure.redis_client import (
    close_redis_client,
    create_redis_client,
)
from app.shared.infrastructure.tts_service import TTSService
from app.shared.infrastructure.unit_of_work import SqlAlchemyAsyncUnitOfWork
from app.zalo.infrastructure.zalo_bot_client import ZaloBotClient


class InfrastructureProvider(Provider):
    """Wires the async database pool, outbox, Redis and shared clients."""

    @provide(scope=Scope.APP)
    async def get_async_engine(self) -> AsyncIterable[AsyncEngine]:
        engine = create_async_engine(
            str(settings.SQLALCHEMY_DATABASE_URI),
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_pre_ping=True,
            pool_recycle=settings.DB_POOL_RECYCLE,
            echo=False,
        )
        try:
            yield engine
        finally:
            await engine.dispose()

    @provide(scope=Scope.APP)
    def get_session_factory(
        self, engine: AsyncEngine
    ) -> async_sessionmaker[AsyncSession]:
        return async_sessionmaker(engine, expire_on_commit=False)

    @provide(scope=Scope.REQUEST)
    async def get_session(
        self, session_factory: async_sessionmaker[AsyncSession]
    ) -> AsyncIterable[AsyncSession]:
        # Read path only: no implicit commit, never auto-flush a write transaction.
        async with session_factory() as session:
            yield session

    @provide(scope=Scope.REQUEST)
    def get_outbox_repository(self, session: AsyncSession) -> AsyncOutboxRepository:
        return AsyncOutboxRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_unit_of_work(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        session: AsyncSession,
    ) -> SqlAlchemyAsyncUnitOfWork:
        return SqlAlchemyAsyncUnitOfWork(session_factory, session=session)

    @provide(scope=Scope.REQUEST)
    def get_async_unit_of_work(
        self, unit_of_work: SqlAlchemyAsyncUnitOfWork
    ) -> AsyncUnitOfWork:
        return unit_of_work

    @provide(scope=Scope.APP)
    async def get_redis_client(self) -> AsyncIterable[Redis]:
        client = create_redis_client()
        try:
            yield client
        finally:
            await close_redis_client(client)

    @provide(scope=Scope.APP)
    async def get_job_queue_port(self) -> AsyncIterable[JobQueuePort]:
        adapter = ArqJobQueueAdapter()
        try:
            yield adapter
        finally:
            await adapter.aclose()

    @provide(scope=Scope.APP)
    def get_email_service(self) -> EmailService:
        return EmailService()

    @provide(scope=Scope.APP)
    def get_minio_service(self) -> MinioService:
        return MinioService()

    @provide(scope=Scope.APP)
    def get_discord_service(self) -> DiscordService:
        return DiscordService()

    @provide(scope=Scope.APP)
    def get_tts_service(self) -> TTSService:
        return TTSService()

    @provide(scope=Scope.APP)
    def get_zalo_bot_client(self) -> ZaloBotClient:
        return ZaloBotClient()

    @provide(scope=Scope.REQUEST)
    def get_async_notification_dispatcher(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        discord_service: DiscordService,
        zalo_bot: ZaloBotClient,
    ) -> AsyncNotificationDispatcher:
        return AsyncNotificationDispatcher(
            in_app_store=SqlAlchemyAsyncInAppNotificationStore(session_factory),
            channels=[
                DiscordNotificationChannel(discord_service),
                ZaloNotificationChannel(zalo_bot),
            ],
        )


__all__ = ["InfrastructureProvider"]
