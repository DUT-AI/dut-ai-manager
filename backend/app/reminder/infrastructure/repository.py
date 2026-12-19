"""Async SQL repositories for notifications and push subscriptions."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

from sqlalchemy import delete, desc, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.reminder.domain.entity import (
    Notification,
    NotificationCategory,
    PushSubscription,
    ReminderStage,
    TaskType,
)
from app.reminder.domain.repository import (
    NotificationRepositoryPort,
    PushSubscriptionRepositoryPort,
)
from app.reminder.infrastructure.model import (
    NotificationModel,
    PushSubscriptionModel,
)


class AsyncNotificationRepository(NotificationRepositoryPort):
    """Request-scoped async repository for notification feeds and reminder dedup."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, notification: Notification) -> Notification:
        model = NotificationModel.from_entity(notification)
        self.session.add(model)
        await self.session.flush()
        if model.id is not None:
            notification.id = model.id
        return notification

    async def record_reminder_notification(
        self, notification: Notification
    ) -> Notification:
        return await self.add(notification)

    async def get_user_notifications(
        self,
        user_id: int,
        category: NotificationCategory | None = None,
        is_read: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]:
        conditions = [NotificationModel.user_id == user_id]
        if category is not None:
            conditions.append(
                func.lower(NotificationModel.category) == category.value.lower()
            )
        if is_read is not None:
            conditions.append(NotificationModel.is_read == is_read)
        total = int(
            await self.session.scalar(
                select(func.count(NotificationModel.id)).where(*conditions)
            )
            or 0
        )
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        stmt = (
            select(NotificationModel)
            .where(*conditions)
            .order_by(desc(NotificationModel.created_at))
            .offset((safe_page - 1) * safe_size)
            .limit(safe_size)
        )
        models = (await self.session.scalars(stmt)).all()
        return [model.to_entity() for model in models], total

    async def get_unread_count(self, user_id: int) -> int:
        count = await self.session.scalar(
            select(func.count(NotificationModel.id)).where(
                NotificationModel.user_id == user_id,
                NotificationModel.is_read.is_(False),
            )
        )
        return int(count or 0)

    async def mark_as_read(
        self, notification_id: int, user_id: int
    ) -> Notification | None:
        stmt = select(NotificationModel).where(
            NotificationModel.id == notification_id,
            NotificationModel.user_id == user_id,
        )
        model = (await self.session.scalars(stmt)).first()
        if model is None:
            return None
        model.is_read = True
        model.read_at = datetime.now(UTC)
        model.updated_at = datetime.now(UTC)
        await self.session.flush()
        return model.to_entity()

    async def mark_all_as_read(self, user_id: int) -> int:
        now = datetime.now(UTC)
        stmt = (
            update(NotificationModel)
            .where(
                NotificationModel.user_id == user_id,
                NotificationModel.is_read.is_(False),
            )
            .values(is_read=True, read_at=now, updated_at=now)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return int(cast(CursorResult, result).rowcount or 0)

    async def delete_by_id_and_user(
        self, notification_id: int, user_id: int
    ) -> bool:
        stmt = delete(NotificationModel).where(
            NotificationModel.id == notification_id,
            NotificationModel.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        cursor_result = cast(CursorResult, result)
        return bool(cursor_result.rowcount and cursor_result.rowcount > 0)

    async def delete_read_by_user(self, user_id: int) -> int:
        stmt = delete(NotificationModel).where(
            NotificationModel.user_id == user_id,
            NotificationModel.is_read.is_(True),
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return int(cast(CursorResult, result).rowcount or 0)

    async def delete_read_before(self, cutoff: datetime) -> int:
        stmt = delete(NotificationModel).where(
            NotificationModel.is_read.is_(True),
            NotificationModel.created_at < cutoff,
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return int(cast(CursorResult, result).rowcount or 0)

    async def has_reminder_been_sent(
        self,
        task_type: TaskType,
        task_id: int,
        user_id: int,
        stage: ReminderStage,
    ) -> bool:
        stmt = (
            select(NotificationModel.id)
            .where(
                NotificationModel.task_type == task_type.value,
                NotificationModel.task_id == task_id,
                NotificationModel.user_id == user_id,
                NotificationModel.reminder_stage == stage.value,
            )
            .limit(1)
        )
        return (await self.session.scalar(stmt)) is not None

    async def get_last_reminder_time(
        self,
        task_type: TaskType,
        task_id: int,
        user_id: int,
    ) -> datetime | None:
        stmt = (
            select(NotificationModel.created_at)
            .where(
                NotificationModel.task_type == task_type.value,
                NotificationModel.task_id == task_id,
                NotificationModel.user_id == user_id,
            )
            .order_by(desc(NotificationModel.created_at))
            .limit(1)
        )
        return await self.session.scalar(stmt)


class AsyncPushSubscriptionRepository(PushSubscriptionRepositoryPort):
    """Request-scoped async repository for Web Push subscriptions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save_or_update(
        self,
        user_id: int,
        endpoint: str,
        p256dh: str,
        auth: str,
        user_agent: str | None = None,
    ) -> PushSubscription:
        stmt = select(PushSubscriptionModel).where(
            PushSubscriptionModel.endpoint == endpoint
        )
        existing = (await self.session.scalars(stmt)).first()
        now = datetime.now(UTC)
        if existing is not None:
            existing.user_id = user_id
            existing.p256dh = p256dh
            existing.auth = auth
            existing.user_agent = user_agent
            existing.is_active = True
            existing.updated_at = now
            await self.session.flush()
            return existing.to_entity()
        model = PushSubscriptionModel(
            user_id=user_id,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            user_agent=user_agent,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self.session.add(model)
        await self.session.flush()
        return model.to_entity()

    async def get_by_endpoint(self, endpoint: str) -> PushSubscription | None:
        stmt = select(PushSubscriptionModel).where(
            PushSubscriptionModel.endpoint == endpoint
        )
        model = (await self.session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def get_active_by_user_id(
        self, user_id: int
    ) -> list[PushSubscription]:
        stmt = select(PushSubscriptionModel).where(
            PushSubscriptionModel.user_id == user_id,
            PushSubscriptionModel.is_active.is_(True),
        )
        models = (await self.session.scalars(stmt)).all()
        return [model.to_entity() for model in models]

    async def deactivate_endpoint(self, endpoint: str) -> bool:
        stmt = (
            update(PushSubscriptionModel)
            .where(PushSubscriptionModel.endpoint == endpoint)
            .values(is_active=False, updated_at=datetime.now(UTC))
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return int(cast(CursorResult, result).rowcount or 0) > 0

    async def update_last_used(self, subscription_id: int) -> None:
        stmt = (
            update(PushSubscriptionModel)
            .where(PushSubscriptionModel.id == subscription_id)
            .values(last_used_at=datetime.now(UTC), updated_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)
        await self.session.flush()

    async def delete_endpoint(self, endpoint: str) -> bool:
        stmt = select(PushSubscriptionModel).where(
            PushSubscriptionModel.endpoint == endpoint
        )
        model = (await self.session.scalars(stmt)).first()
        if model is None:
            return False
        await self.session.delete(model)
        await self.session.flush()
        return True


__all__ = [
    "AsyncNotificationRepository",
    "AsyncPushSubscriptionRepository",
]
