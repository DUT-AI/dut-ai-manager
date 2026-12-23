"""Fully asynchronous notification dispatcher for the dedicated Worker.

The dispatcher never borrows the HTTP request ``AsyncSession`` and never spawns
``asyncio.create_task`` fire-and-forget work. In-app persistence is mandatory
and happens first on an isolated session; peripheral channels are then fanned
out concurrently with fault isolation so one broken provider cannot block the
others.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

from loguru import logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.shared.domain.exceptions import DomainError, ValidationDomainError
from app.shared.infrastructure.notification.channel import (
    ChannelDeliveryResult,
    ChannelType,
)
from app.shared.infrastructure.notification.recipient import (
    NotificationRecipient,
)
from app.shared.infrastructure.notification_payload import NotificationPayload


class AsyncNotificationChannel(Protocol):
    """Async-only contract implemented by every peripheral channel adapter."""

    @property
    def channel_type(self) -> ChannelType: ...

    async def send(
        self, user: NotificationRecipient, payload: NotificationPayload
    ) -> ChannelDeliveryResult: ...


@runtime_checkable
class AsyncRoomNotificationChannel(Protocol):
    """Async channel adapter capable of posting to a shared room/channel."""

    @property
    def channel_type(self) -> ChannelType: ...

    async def send_room(
        self, room_id: str, payload: NotificationPayload
    ) -> ChannelDeliveryResult: ...


class AsyncInAppNotificationStore(Protocol):
    """Persistence boundary for the mandatory in-app notification feed."""

    async def save(
        self, recipient: NotificationRecipient, payload: NotificationPayload
    ) -> None: ...


class SqlAlchemyAsyncInAppNotificationStore:
    """Store notifications on an isolated ``AsyncSession`` owned by the Worker."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def save(
        self, recipient: NotificationRecipient, payload: NotificationPayload
    ) -> None:
        if recipient.id is None:
            raise ValidationDomainError(
                "Không thể lưu thông báo cho người nhận chưa có ID"
            )

        now = datetime.now(UTC)
        category = payload.category.value.lower()
        level = payload.level.value.upper()
        task_type = (
            payload.task_type.upper() if payload.task_type else None
        )
        reminder_stage = (
            payload.reminder_stage.upper() if payload.reminder_stage else None
        )
        async with self._session_factory() as session:
            # Raw INSERT keeps the shared kernel free of any business ORM model
            # import (business modules are reconnected in Phases 3-6).
            await session.execute(
                text(
                    """
                    INSERT INTO notifications
                        (user_id, title, content, category, level, action_url,
                         is_read, task_type, task_id, reminder_stage,
                         created_at, updated_at)
                    VALUES
                        (:user_id, :title, :content, :category, :level, :action_url,
                         FALSE, :task_type, :task_id, :reminder_stage,
                         :created_at, :updated_at)
                    """
                ),
                {
                    "user_id": recipient.id,
                    "title": payload.title,
                    "content": payload.content,
                    "category": category,
                    "level": level,
                    "action_url": payload.action_url,
                    "task_type": task_type,
                    "task_id": payload.task_id,
                    "reminder_stage": reminder_stage,
                    "created_at": now,
                    "updated_at": now,
                },
            )
            await session.commit()


class AsyncNotificationDispatcher:
    """Persist in-app first, then fan out to peripheral channels concurrently."""

    def __init__(
        self,
        in_app_store: AsyncInAppNotificationStore,
        channels: Iterable[AsyncNotificationChannel] = (),
    ) -> None:
        self._in_app_store = in_app_store
        self._channels = tuple(channels)

    async def dispatch(
        self, recipient: NotificationRecipient, payload: NotificationPayload
    ) -> dict[str, ChannelDeliveryResult]:
        # 1. Mandatory in-app persistence on the Worker's own AsyncSession.
        try:
            await self._in_app_store.save(recipient, payload)
        except Exception as exc:
            raise DomainError(
                "Không thể lưu thông báo In-App",
                details={"user_id": recipient.id},
            ) from exc

        results: dict[str, ChannelDeliveryResult] = {
            ChannelType.IN_APP.value: ChannelDeliveryResult(
                channel=ChannelType.IN_APP,
                success=True,
                status="SAVED",
            )
        }

        # 2. Best-effort peripheral fan-out with full fault isolation.
        raw_results = await asyncio.gather(
            *(channel.send(recipient, payload) for channel in self._channels),
            return_exceptions=True,
        )

        for channel, raw_result in zip(self._channels, raw_results, strict=True):
            name = channel.channel_type.value
            if isinstance(raw_result, Exception):
                logger.error(
                    f"AsyncNotificationDispatcher: channel {name} failed: {raw_result}"
                )
                results[name] = ChannelDeliveryResult(
                    channel=channel.channel_type,
                    success=False,
                    status="FAILED",
                    error_message=str(raw_result),
                )
            elif isinstance(raw_result, ChannelDeliveryResult):
                results[name] = raw_result

        return results

    async def dispatch_room(
        self,
        room_id: str,
        payload: NotificationPayload,
    ) -> ChannelDeliveryResult:
        """Send a notification embed to a shared Discord room with fault isolation."""
        for channel in self._channels:
            if channel.channel_type == ChannelType.DISCORD and isinstance(
                channel, AsyncRoomNotificationChannel
            ):
                try:
                    return await channel.send_room(room_id, payload)
                except Exception as exc:
                    logger.error(
                        f"AsyncNotificationDispatcher: discord room {room_id} failed: {exc}"
                    )
                    return ChannelDeliveryResult(
                        channel=ChannelType.DISCORD,
                        success=False,
                        status="FAILED",
                        error_message=str(exc),
                    )

        logger.warning(
            "AsyncNotificationDispatcher: Discord room channel is not configured."
        )
        return ChannelDeliveryResult(
            channel=ChannelType.DISCORD,
            success=False,
            status="NOT_CONFIGURED",
        )


__all__ = [
    "AsyncInAppNotificationStore",
    "AsyncNotificationChannel",
    "AsyncNotificationDispatcher",
    "AsyncRoomNotificationChannel",
    "SqlAlchemyAsyncInAppNotificationStore",
]
