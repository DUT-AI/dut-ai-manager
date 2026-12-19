"""Plain-text reminder dispatcher over ``NotificationDispatchPort``."""

from __future__ import annotations

from datetime import datetime

from loguru import logger

from app.core.config import settings
from app.reminder.contracts import (
    NotificationDispatchPort,
    PlainTextNotificationDto,
)
from app.reminder.domain.entity import (
    NotificationCategory,
    NotificationLevel,
    ReminderStage,
    ReminderStatus,
    TaskType,
)
from app.shared.domain.datetime_types import ensure_utc, to_user_time
from app.shared.domain.exceptions import DomainError
from app.user.contracts import UserQueryPort


def format_remaining_time(hours_left: float) -> str:
    if hours_left <= 0:
        return "Đã quá hạn!"
    total_minutes = int(hours_left * 60)
    hours = total_minutes // 60
    minutes = total_minutes % 60
    if hours > 24:
        days = hours // 24
        rem_hours = hours % 24
        return f"{days} ngày {rem_hours} giờ"
    if hours > 0:
        return f"{hours} giờ {minutes} phút"
    return f"{minutes} phút"


class ReminderDispatcher:
    def __init__(
        self,
        dispatch_port: NotificationDispatchPort,
        user_query: UserQueryPort,
    ) -> None:
        self._dispatch_port = dispatch_port
        self._user_query = user_query

    async def dispatch(
        self,
        *,
        task_type: TaskType,
        task_id: int,
        task_title: str,
        user_id: int,
        deadline: datetime,
        stage: ReminderStage,
        action_url: str,
        now: datetime,
    ) -> ReminderStatus:
        user = await self._user_query.get_summary(user_id)
        if user is None:
            return ReminderStatus.FAILED
        deadline_utc = ensure_utc(deadline)
        now_utc = ensure_utc(now)
        hours_left = max(
            0.1, (deadline_utc - now_utc).total_seconds() / 3600.0
        )
        local_deadline = to_user_time(deadline_utc, user.timezone)
        deadline_str = local_deadline.strftime("%d/%m/%Y %H:%M")
        time_left_str = format_remaining_time(hours_left)
        category_map = {
            TaskType.HOMEWORK: NotificationCategory.HOMEWORK,
            TaskType.DUTY: NotificationCategory.DUTY,
            TaskType.MEETING_EVALUATION: NotificationCategory.MEETING,
            TaskType.MEETING: NotificationCategory.MEETING,
        }
        category = category_map.get(task_type, NotificationCategory.SYSTEM)
        level = (
            NotificationLevel.CRITICAL
            if stage.is_critical
            else NotificationLevel.WARNING
        )
        is_urgent = stage in (
            ReminderStage.OFFSET_1H,
            ReminderStage.OFFSET_4H,
            ReminderStage.FIXED_1930,
            ReminderStage.FIXED_2200,
        )
        type_name = {
            TaskType.HOMEWORK: "Bài tập về nhà",
            TaskType.DUTY: "Trực nhật vệ sinh",
            TaskType.MEETING_EVALUATION: "Đánh giá cuộc họp",
            TaskType.MEETING: "Buổi họp / Sinh hoạt",
        }.get(task_type, "Nhiệm vụ")
        full_action_url = (
            action_url
            if action_url.startswith("http")
            else f"{settings.FRONTEND_URL}{action_url}"
        )
        if task_type == TaskType.MEETING:
            prefix = "🚨 [CẢNH BÁO GẤP]" if is_urgent else "⏰ [NHẮC NHỞ LỊCH HỌP]"
            title = f"{prefix} Buổi họp / Sinh hoạt: {task_title}"
            content = (
                f"Chào bạn! Bạn có lịch tham gia buổi sinh hoạt {task_title} sắp diễn ra.\n\n"
                f"Thời gian bắt đầu: {deadline_str}\n"
                f"Thời gian còn lại: {time_left_str}\n\n"
                "Lưu ý: Vui lòng có mặt đúng giờ và hoàn tất điểm danh trước khi bắt đầu buổi sinh hoạt.\n\n"
                f"👉 Xem chi tiết và điểm danh tại: {full_action_url}"
            )
        else:
            prefix = "🚨 [CẢNH BÁO GẤP]" if is_urgent else "⏰ [NHẮC NHỞ HẠN CHÓT]"
            title = f"{prefix} {type_name}: {task_title}"
            content = (
                f"Chào bạn! Bạn có nhiệm vụ {task_title} sắp đến hạn nộp.\n\n"
                f"Hạn chót: {deadline_str}\n"
                f"Thời gian còn lại: {time_left_str}\n\n"
                "Lưu ý: Vui lòng hoàn thành và nộp trước thời hạn trên để tránh bị hệ thống tự động ghi nhận lỗi vi phạm vào cuối ngày.\n\n"
                f"👉 Nộp bài ngay tại: {full_action_url}"
            )
        notification = PlainTextNotificationDto(
            recipient_user_id=user_id,
            title=title,
            content=content,
            category=category.value,
            level=level.value,
            action_url=full_action_url,
            task_type=task_type.value,
            task_id=task_id,
            reminder_stage=stage.value,
        )
        try:
            await self._dispatch_port.enqueue_user_notification(notification)
            return ReminderStatus.SENT
        except DomainError as exc:
            logger.error(
                f"Reminder dispatch failed for user {user_id}: {exc.message}"
            )
            return ReminderStatus.FAILED


__all__ = ["ReminderDispatcher", "format_remaining_time"]
