"""Outbox consumer: reschedule linked duties when a meeting changes time."""

from __future__ import annotations

from zoneinfo import ZoneInfo

from app.duty.application.event_handlers.recipient import build_recipient
from app.duty.application.ports import (
    DutyRepositoryPort,
    NotificationDedupPort,
)
from app.meeting.contracts import MeetingScheduleUpdatedEvent
from app.shared.domain.outbox import OutboxEventRecord
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.contracts import UserQueryPort

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


class OnMeetingScheduleUpdatedDutyHandler:
    def __init__(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> None:
        self._duty_repo = duty_repo
        self._uow = uow
        self._user_query = user_query
        self._dispatcher = dispatcher
        self._dedup = dedup

    async def handle(self, record: OutboxEventRecord) -> None:
        event = MeetingScheduleUpdatedEvent.model_validate(record.payload)
        start_vn = event.start_time.astimezone(_VN_TZ)
        end_vn = event.end_time.astimezone(_VN_TZ)
        duty_date = start_vn.date()
        start_time = start_vn.time().replace(tzinfo=None)
        end_time = end_vn.time().replace(tzinfo=None)

        async with self._uow:
            duties = await self._duty_repo.get_by_meeting_id(event.meeting_id)
            changed: list[tuple[int, list[int]]] = []
            for duty in duties:
                if duty.id is None:
                    continue
                if duty.apply_meeting_schedule(
                    duty_date=duty_date,
                    start_time=start_time,
                    end_time=end_time,
                ):
                    await self._duty_repo.update(duty)
                    changed.append(
                        (duty.id, list(duty.assigned_user_ids))
                    )
            if not changed:
                await self._uow.commit()
                return
            await self._uow.commit()

        title = "Lịch trực nhật đã được cập nhật"
        content = (
            f"Buổi họp #{event.meeting_id} '{event.title}' đổi lịch sang "
            f"{start_vn.strftime('%H:%M')} - {end_vn.strftime('%H:%M')} ngày "
            f"{duty_date.strftime('%d/%m/%Y')}. Lịch trực nhật liên quan đã được cập nhật."
        )
        notified: set[int] = set()
        for duty_id, user_ids in changed:
            for user_id in user_ids:
                if user_id in notified:
                    continue
                notified.add(user_id)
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
                        level=NotificationLevel.WARNING,
                        task_type="duty",
                        task_id=duty_id,
                        metadata={
                            "meeting_id": event.meeting_id,
                            "duty_id": duty_id,
                        },
                    ),
                )


__all__ = ["OnMeetingScheduleUpdatedDutyHandler"]
