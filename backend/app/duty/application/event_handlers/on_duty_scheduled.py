"""Outbox consumer: notify responsible users about a scheduled duty."""

from __future__ import annotations

from app.duty.application.event_handlers.recipient import build_recipient
from app.duty.application.ports import NotificationDedupPort
from app.duty.contracts import DutyScheduledEvent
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


class OnDutyScheduledNotificationHandler:
    def __init__(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> None:
        self._user_query = user_query
        self._dispatcher = dispatcher
        self._dedup = dedup

    async def handle(self, record: OutboxEventRecord) -> None:
        event = DutyScheduledEvent.model_validate(record.payload)
        if not event.responsible_user_ids:
            return
        day_str = event.duty_date.strftime("%d/%m/%Y")
        title = "Lịch trực nhật mới"
        content = (
            f"Bạn được phân công trực nhật phòng Lab vào ngày {day_str} "
            f"(mã ca trực #{event.duty_id}). Vui lòng kiểm tra lịch trực nhật."
        )
        for user_id in event.responsible_user_ids:
            recipient = await build_recipient(self._user_query, user_id)
            if recipient is None:
                continue
            if await self._dedup.exists(
                user_id=user_id, title=title, content=content
            ):
                continue
            await self._dispatcher.dispatch(
                recipient,
                NotificationPayload(
                    user_id=user_id,
                    title=title,
                    content=content,
                    category=NotificationCategory.DUTY,
                    level=NotificationLevel.INFO,
                    task_type="duty",
                    task_id=event.duty_id,
                    metadata={
                        "meeting_id": event.meeting_id,
                        "duty_id": event.duty_id,
                    },
                ),
            )


__all__ = ["OnDutyScheduledNotificationHandler"]
