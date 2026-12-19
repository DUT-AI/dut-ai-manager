"""In-App notification channel adapter using Phase 6 async reminder APIs."""

from __future__ import annotations

from datetime import UTC, datetime

from loguru import logger

from app.reminder.domain.entity import (
    Notification,
    NotificationCategory,
    NotificationLevel,
    ReminderStage,
    TaskType,
)
from app.reminder.domain.repository import NotificationRepositoryPort
from app.shared.domain.exceptions import ValidationDomainError
from app.shared.infrastructure.notification.channel import (
    ChannelDeliveryResult,
    ChannelType,
    NotificationChannel,
)
from app.shared.infrastructure.notification.recipient import (
    NotificationRecipient,
)
from app.shared.infrastructure.notification_payload import NotificationPayload


class InAppNotificationChannel(NotificationChannel):
    """Persist notifications in the ``notifications`` table."""

    def __init__(self, notification_repo: NotificationRepositoryPort) -> None:
        self.notification_repo = notification_repo

    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.IN_APP

    async def send(
        self, user: NotificationRecipient, payload: NotificationPayload
    ) -> ChannelDeliveryResult:
        try:
            if user.id is None:
                raise ValidationDomainError(
                    "Không thể lưu thông báo cho người dùng chưa có ID"
                )
            now = datetime.now(UTC)
            category = NotificationCategory(payload.category.value.upper())
            level = NotificationLevel(payload.level.value.upper())
            task_type = (
                TaskType(payload.task_type) if payload.task_type else None
            )
            reminder_stage = (
                ReminderStage(payload.reminder_stage)
                if payload.reminder_stage
                else None
            )
            notification = Notification(
                user_id=user.id,
                title=payload.title,
                content=payload.content,
                category=category,
                level=level,
                action_url=payload.action_url,
                is_read=False,
                task_type=task_type,
                task_id=payload.task_id,
                reminder_stage=reminder_stage,
                created_at=now,
            )
            await self.notification_repo.add(notification)
            return ChannelDeliveryResult(
                channel=ChannelType.IN_APP,
                success=True,
                status="SAVED",
            )
        except (ValidationDomainError, ValueError, KeyError, TypeError) as exc:
            logger.error(
                f"InAppNotificationChannel failed for user {user.id}: {exc}"
            )
            return ChannelDeliveryResult(
                channel=ChannelType.IN_APP,
                success=False,
                status="FAILED",
                error_message=str(exc),
            )


__all__ = ["InAppNotificationChannel"]
