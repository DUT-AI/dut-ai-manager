"""Pure reminder/notification domain entities and value objects."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from app.shared.domain.base_entity import BaseAuditEntity


class TaskType(StrEnum):
    HOMEWORK = "HOMEWORK"
    DUTY = "DUTY"
    MEETING_EVALUATION = "MEETING_EVALUATION"
    MEETING = "MEETING"


class NotificationCategory(StrEnum):
    HOMEWORK = "HOMEWORK"
    DUTY = "DUTY"
    MEETING = "MEETING"
    VIOLATION = "VIOLATION"
    BONUS_POINT = "BONUS_POINT"
    BILLING = "BILLING"
    PERMISSION_REQUEST = "PERMISSION_REQUEST"
    SYSTEM = "SYSTEM"


class NotificationLevel(StrEnum):
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class ReminderStage(StrEnum):
    OFFSET_1D = "OFFSET_1D"
    OFFSET_4H = "OFFSET_4H"
    OFFSET_1H = "OFFSET_1H"
    OFFSET_2D = "OFFSET_2D"
    OFFSET_12H = "OFFSET_12H"
    FIXED_0800 = "FIXED_0800"
    FIXED_1200 = "FIXED_1200"
    FIXED_1930 = "FIXED_1930"
    FIXED_2200 = "FIXED_2200"

    @property
    def is_critical(self) -> bool:
        return self == ReminderStage.OFFSET_1H

    @classmethod
    def calculate_matching_stages(
        cls, deadline: datetime, now: datetime
    ) -> list[ReminderStage]:
        stages: list[ReminderStage] = []
        vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")
        now_utc = (
            now if now.tzinfo is not None else now.replace(tzinfo=vn_tz).astimezone(UTC)
        )
        deadline_utc = (
            deadline
            if deadline.tzinfo is not None
            else deadline.replace(tzinfo=vn_tz).astimezone(UTC)
        )
        diff_hours = (deadline_utc - now_utc).total_seconds() / 3600.0
        if 22.0 <= diff_hours <= 26.0:
            stages.append(cls.OFFSET_1D)
        elif 3.5 <= diff_hours <= 4.5:
            stages.append(cls.OFFSET_4H)
        elif 0.5 <= diff_hours <= 1.5:
            stages.append(cls.OFFSET_1H)
        return stages


class ReminderStatus(StrEnum):
    SENT = "SENT"
    FAILED = "FAILED"
    DM_BLOCKED = "DM_BLOCKED"
    NO_DISCORD_ID = "NO_DISCORD_ID"
    NO_ZALO_ID = "NO_ZALO_ID"
    NO_SUBSCRIPTION = "NO_SUBSCRIPTION"


class Notification(BaseAuditEntity):
    """In-App notification feed row with reminder deduplication metadata."""

    user_id: int
    title: str
    content: str
    category: NotificationCategory = NotificationCategory.SYSTEM
    level: NotificationLevel = NotificationLevel.INFO
    action_url: str | None = None
    is_read: bool = False
    read_at: datetime | None = None
    task_type: TaskType | None = None
    task_id: int | None = None
    reminder_stage: ReminderStage | None = None
    discord_status: ReminderStatus | None = None
    error_message: str | None = None

    def mark_read(self, read_at: datetime) -> None:
        self.is_read = True
        self.read_at = read_at

    @staticmethod
    def is_within_cooldown(
        last_sent_at: datetime | None,
        now: datetime,
        stage: ReminderStage,
        cooldown_hours: float = 3.0,
    ) -> bool:
        if last_sent_at is None:
            return False
        if stage == ReminderStage.OFFSET_1H:
            return False
        return (now - last_sent_at).total_seconds() < cooldown_hours * 3600

    @classmethod
    def create_deadline_reminder(
        cls,
        *,
        user_id: int,
        task_type: TaskType,
        task_id: int,
        task_title: str,
        deadline_str: str,
        time_left_str: str,
        stage: ReminderStage,
        action_url: str,
        now: datetime,
        discord_status: ReminderStatus | None = None,
        error_message: str | None = None,
    ) -> Notification:
        category_map = {
            TaskType.HOMEWORK: NotificationCategory.HOMEWORK,
            TaskType.DUTY: NotificationCategory.DUTY,
            TaskType.MEETING_EVALUATION: NotificationCategory.MEETING,
            TaskType.MEETING: NotificationCategory.MEETING,
        }
        level = (
            NotificationLevel.CRITICAL
            if stage.is_critical
            else NotificationLevel.WARNING
        )
        if task_type == TaskType.MEETING:
            title = f"Nhắc nhở cuộc họp sắp diễn ra: {task_title}"
            content = (
                f"Cuộc họp {task_title} sẽ bắt đầu lúc {deadline_str} "
                f"(còn lại {time_left_str}). Vui lòng chuẩn bị tham gia và điểm danh đúng giờ."
            )
        else:
            title = f"Nhắc nhở hạn chót: {task_title}"
            content = (
                f"Nhiệm vụ {task_title} có hạn chót lúc {deadline_str} "
                f"(còn lại {time_left_str}). Vui lòng hoàn thành để tránh vi phạm."
            )
        return cls(
            user_id=user_id,
            title=title,
            content=content,
            category=category_map.get(task_type, NotificationCategory.SYSTEM),
            level=level,
            action_url=action_url,
            is_read=False,
            task_type=task_type,
            task_id=task_id,
            reminder_stage=stage,
            discord_status=discord_status,
            error_message=error_message,
            created_at=now,
        )


class PushSubscription(BaseAuditEntity):
    """Web Push VAPID subscription for one device."""

    user_id: int
    endpoint: str
    p256dh: str
    auth: str
    user_agent: str | None = None
    is_active: bool = True
    last_used_at: datetime | None = None

    def deactivate(self) -> None:
        self.is_active = False

    def mark_used(self, used_at: datetime) -> None:
        self.last_used_at = used_at


__all__ = [
    "Notification",
    "NotificationCategory",
    "NotificationLevel",
    "PushSubscription",
    "ReminderStage",
    "ReminderStatus",
    "TaskType",
]
