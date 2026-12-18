"""Outbox consumer: notify newly enrolled trainee about linked duty schedule."""

from __future__ import annotations

from app.duty.application.event_handlers.recipient import build_recipient
from app.duty.application.ports import NotificationDedupPort
from app.duty.contracts import DutyQueryPort
from app.meeting.contracts import TraineeEnrolledInMeetingEvent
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


class OnTraineeEnrolledDutyHandler:
    def __init__(
        self,
        duty_query: DutyQueryPort,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> None:
        self._duty_query = duty_query
        self._user_query = user_query
        self._dispatcher = dispatcher
        self._dedup = dedup

    async def handle(self, record: OutboxEventRecord) -> None:
        event = TraineeEnrolledInMeetingEvent.model_validate(record.payload)
        duties = await self._duty_query.get_active_duties_by_meeting(
            event.meeting_id
        )
        if not duties:
            return
        recipient = await build_recipient(self._user_query, event.user_id)
        if recipient is None:
            return
        duty = duties[0]
        title = "Bạn được phân công trực nhật phòng Lab"
        content = (
            f"Bạn vừa tham gia buổi họp #{event.meeting_id} và có lịch trực nhật "
            f"vào ngày {duty.duty_date.strftime('%d/%m/%Y')} "
            f"(nhóm: {', '.join(duty.team_names) or 'N/A'}). "
            "Vui lòng kiểm tra lịch trực nhật."
        )
        if await self._dedup.exists(
            user_id=event.user_id, title=title, content=content
        ):
            return
        await self._dispatcher.dispatch(
            recipient,
            NotificationPayload(
                user_id=event.user_id,
                title=title,
                content=content,
                category=NotificationCategory.DUTY,
                level=NotificationLevel.INFO,
                task_type="duty",
                task_id=duty.id,
                metadata={"meeting_id": event.meeting_id, "duty_id": duty.id},
            ),
        )


__all__ = ["OnTraineeEnrolledDutyHandler"]
