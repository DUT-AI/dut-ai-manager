"""Outbox consumer: notify assignees when a homework is assigned."""

from __future__ import annotations

from dataclasses import dataclass

from app.homework.contracts import HomeworkAssignedEvent
from app.shared.domain.outbox import OutboxEventRecord
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.contracts import UserQueryPort


@dataclass(frozen=True)
class _Recipient:
    id: int
    name: str
    email: str
    avatar_url: str | None = None
    discord_id: str | None = None
    zalo_bot_id: str | None = None


async def _build_recipient(
    user_query: UserQueryPort, user_id: int
) -> _Recipient | None:
    summary = await user_query.get_summary(user_id)
    contact = await user_query.get_contact(user_id)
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
    return _Recipient(
        id=user_id,
        name=name,
        email=email,
        avatar_url=avatar_url,
        discord_id=contact.discord_id if contact is not None else None,
        zalo_bot_id=contact.zalo_bot_id if contact is not None else None,
    )


class OnHomeworkAssignedNotificationHandler:
    def __init__(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> None:
        self._user_query = user_query
        self._dispatcher = dispatcher

    async def handle(self, record: OutboxEventRecord) -> None:
        event = HomeworkAssignedEvent.model_validate(record.payload)
        title = "Bài tập mới được giao"
        for user_id, deadline in event.assignee_deadlines.items():
            recipient = await _build_recipient(self._user_query, user_id)
            if recipient is None:
                continue
            content = (
                f"Bạn được giao bài tập '{event.title}' "
                f"(hạn nộp: {deadline.strftime('%H:%M %d/%m/%Y')})."
            )
            await self._dispatcher.dispatch(
                recipient,
                NotificationPayload(
                    user_id=user_id,
                    title=title,
                    content=content,
                    category=NotificationCategory.HOMEWORK,
                    level=NotificationLevel.INFO,
                    task_type="homework",
                    task_id=event.homework_id,
                    metadata={"homework_id": event.homework_id},
                ),
            )


__all__ = ["OnHomeworkAssignedNotificationHandler"]
