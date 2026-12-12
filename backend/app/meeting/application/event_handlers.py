import asyncio
from datetime import datetime

from loguru import logger

from app.meeting.domain.events import (
    MeetingCreated,
    ParticipantCheckedIn,
)
from app.shared.application.event_handler import EventHandler
from app.shared.domain.datetime_types import DEFAULT_TIMEZONE, to_user_time
from app.shared.infrastructure.notification.background import (
    background_request_container,
)
from app.shared.infrastructure.notification.dispatcher import (
    UnifiedNotificationDispatcher,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.infrastructure.repository import UserRepository


class MeetingNotificationHandler(EventHandler):
    """Xử lý gửi thông báo đa kênh (In-App DB, Discord, Zalo, Web Push) cho các sự kiện của Meeting."""

    def __init__(
        self,
        dispatcher: UnifiedNotificationDispatcher,
        user_repo: UserRepository,
    ):
        self.dispatcher = dispatcher
        self.user_repo = user_repo

    async def handle(self, event: ParticipantCheckedIn | MeetingCreated) -> None:
        """EntryPoint cho EventBus, điều hướng tới các hàm xử lý cụ thể."""
        if isinstance(event, ParticipantCheckedIn):
            await self._handle_check_in(event)
        elif isinstance(event, MeetingCreated):
            await self._handle_meeting_created(event)

    async def _handle_check_in(self, event: ParticipantCheckedIn) -> None:
        """Thông báo cho người dùng khi họ check-in thành công."""
        try:
            logger.info(
                f"Handling ParticipantCheckedIn for user {event.user_id} in meeting {event.meeting_id}"
            )
            asyncio.create_task(self._send_check_in_notification_task(event))
        except Exception as e:
            logger.error(f"Error in MeetingNotificationHandler.handle_check_in: {e}")

    async def _send_check_in_notification_task(
        self, event: ParticipantCheckedIn
    ) -> None:
        """Hàm chạy ngầm gửi thông báo check-in với Dishka request scope độc lập."""
        try:
            async with background_request_container() as bg_container:
                bg_user_repo = await bg_container.get(UserRepository)
                bg_dispatcher = await bg_container.get(UnifiedNotificationDispatcher)
                user = bg_user_repo.get_by_id(event.user_id)
                user_tz = user.timezone if user else DEFAULT_TIMEZONE
                local_check_in = to_user_time(event.check_in_at, user_tz)
                check_in_time = local_check_in.strftime("%H:%M:%S ngày %d/%m/%Y")
                status_text = "🔴 Trễ" if event.is_late else "🟢 Đúng giờ"

                fields = [
                    {"name": "⏰ Thời gian", "value": check_in_time, "inline": True},
                    {"name": "📊 Trạng thái", "value": status_text, "inline": True},
                ]

                payload = NotificationPayload(
                    user_id=event.user_id,
                    title="✅ ĐIỂM DANH THÀNH CÔNG",
                    content=(
                        f"Bạn vừa thực hiện điểm danh thành công tại buổi học/họp: {event.meeting_title}."
                    ),
                    category=NotificationCategory.MEETING,
                    level=NotificationLevel.SUCCESS
                    if not event.is_late
                    else NotificationLevel.WARNING,
                    image_asset="meme-lam-viec.webp",
                    action_url=f"/meetings/{event.meeting_id}",
                    fields=fields,
                )

                if user is not None:
                    await bg_dispatcher.dispatch_now_for_user(user, payload)
                else:
                    await bg_dispatcher.dispatch_now(payload)
        except Exception as e:
            logger.error(f"Unexpected error in check-in notification task: {e}")

    async def _handle_meeting_created(self, event: MeetingCreated) -> None:
        """Thông báo cho tất cả người dùng khi có buổi họp mới được tạo."""
        try:
            logger.info(f"Handling MeetingCreated for meeting {event.meeting_id}")
            if not event.user_ids:
                logger.warning(f"No users found for meeting {event.meeting_id}")
                return

            asyncio.create_task(self._send_meeting_notification_task(event))
        except Exception as e:
            logger.error(
                f"Error in MeetingNotificationHandler._handle_meeting_created: {e}"
            )

    async def _send_meeting_notification_task(self, event: MeetingCreated) -> None:
        """Hàm chạy ngầm gửi thông báo khi có buổi họp mới được tạo (session độc lập)."""
        try:
            try:
                start_dt = datetime.fromisoformat(event.start_time)
                end_dt = datetime.fromisoformat(event.end_time)
            except Exception:
                start_dt = None
                end_dt = None

            title_prefix = "📅 LỊCH SINH HOẠT MỚI"
            description = f"Bạn có lịch sinh hoạt mới: {event.title}"
            image_asset = "anh-nhac-em-meme-9.webp"

            async with background_request_container() as bg_container:
                bg_user_repo = await bg_container.get(UserRepository)
                bg_dispatcher = await bg_container.get(UnifiedNotificationDispatcher)
                users = bg_user_repo.get_by_ids(event.user_ids)
                if not users:
                    logger.warning(f"No users found for meeting {event.meeting_id}")
                    return

                for user in users:
                    assert user.id is not None
                    if start_dt and end_dt:
                        local_start = to_user_time(start_dt, user.timezone)
                        local_end = to_user_time(end_dt, user.timezone)
                        time_range = f"{local_start.strftime('%H:%M')} - {local_end.strftime('%H:%M')} ngày {local_start.strftime('%d/%m/%Y')}"
                    else:
                        time_range = f"{event.start_time} - {event.end_time}"
                    fields = [
                        {"name": "⏰ Thời gian", "value": time_range, "inline": False}
                    ]
                    payload = NotificationPayload(
                        user_id=user.id,
                        title=title_prefix,
                        content=(
                            f"Chào {user.name}!\n"
                            f"{description}\n"
                            f"Vui lòng kiểm tra và sắp xếp tham gia đúng giờ."
                        ),
                        category=NotificationCategory.MEETING,
                        level=NotificationLevel.INFO,
                        image_asset=image_asset,
                        action_url=f"/meetings/{event.meeting_id}",
                        fields=fields,
                    )
                    await bg_dispatcher.dispatch_now_for_user(user, payload)

            logger.info(f"Finished sending meeting notification for {event.meeting_id}")
        except Exception as e:
            logger.error(f"Unexpected error in meeting notification task: {e}")
