"""Adapter implementing ``NotificationDispatchPort`` over async dispatcher."""

from __future__ import annotations

from dataclasses import dataclass

from loguru import logger

from app.reminder.contracts import (
    NotificationDispatchPort,
    PlainTextNotificationDto,
)
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.contracts import UserContactDto, UserQueryPort, UserSummaryDto


@dataclass(frozen=True)
class ReminderNotificationRecipient:
    id: int
    name: str
    email: str
    avatar_url: str | None = None
    discord_id: str | None = None
    zalo_bot_id: str | None = None


async def build_recipient(
    user_query: UserQueryPort, user_id: int
) -> ReminderNotificationRecipient | None:
    summary: UserSummaryDto | None = await user_query.get_summary(user_id)
    contact: UserContactDto | None = await user_query.get_contact(user_id)
    if summary is None:
        if contact is None:
            return None
        name = contact.name
        email = contact.email
        avatar_url = None
    else:
        name = summary.name
        email = summary.email
        avatar_url = summary.avatar_url
    return ReminderNotificationRecipient(
        id=user_id,
        name=name,
        email=email,
        avatar_url=avatar_url,
        discord_id=contact.discord_id if contact is not None else None,
        zalo_bot_id=contact.zalo_bot_id if contact is not None else None,
    )


class SqlNotificationDispatchPort(NotificationDispatchPort):
    """Dispatch plain-text notifications through ``AsyncNotificationDispatcher``."""

    def __init__(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> None:
        self._user_query = user_query
        self._dispatcher = dispatcher

    async def enqueue_user_notification(
        self, notification: PlainTextNotificationDto
    ) -> None:
        recipient = await build_recipient(
            self._user_query, notification.recipient_user_id
        )
        if recipient is None:
            logger.warning(
                f"Reminder dispatch skipped: user {notification.recipient_user_id} not found"
            )
            return
        category = NotificationCategory(notification.category)
        level = NotificationLevel(notification.level)
        payload = NotificationPayload(
            user_id=notification.recipient_user_id,
            title=notification.title,
            content=notification.content,
            category=category,
            level=level,
            action_url=notification.action_url,
            task_type=notification.task_type,
            task_id=notification.task_id,
            reminder_stage=notification.reminder_stage,
        )
        await self._dispatcher.dispatch(recipient, payload)


__all__ = [
    "ReminderNotificationRecipient",
    "SqlNotificationDispatchPort",
    "build_recipient",
]
