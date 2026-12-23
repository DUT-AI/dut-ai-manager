"""Frozen DTOs for the ``reminder`` module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.reminder.domain.entity import (
    Notification,
    NotificationCategory,
    NotificationLevel,
    ReminderStage,
    ReminderStatus,
    TaskType,
)


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class NotificationDto(_FrozenDto):
    id: int
    user_id: int
    title: str
    content: str
    category: NotificationCategory
    level: NotificationLevel
    action_url: str | None = None
    is_read: bool = False
    read_at: datetime | None = None
    task_type: TaskType | None = None
    task_id: int | None = None
    reminder_stage: ReminderStage | None = None
    created_at: datetime


def to_notification_dto(entity: Notification) -> NotificationDto:
    if entity.id is None:
        raise ValueError("Notification must have an ID")
    return NotificationDto(
        id=entity.id,
        user_id=entity.user_id,
        title=entity.title,
        content=entity.content,
        category=entity.category,
        level=entity.level,
        action_url=entity.action_url,
        is_read=entity.is_read,
        read_at=entity.read_at,
        task_type=entity.task_type,
        task_id=entity.task_id,
        reminder_stage=entity.reminder_stage,
        created_at=entity.created_at,
    )


class UnreadCountDto(_FrozenDto):
    unread_count: int


class ReminderScanDetailDto(_FrozenDto):
    task_type: TaskType
    task_id: int
    user_id: int
    stage: ReminderStage
    status: ReminderStatus


class TriggerReminderScanResponseDto(_FrozenDto):
    scanned_at: datetime
    total_tasks_scanned: int
    total_reminders_sent: int
    total_skipped_already_sent: int
    total_failed: int
    details: list[ReminderScanDetailDto] = Field(default_factory=list)


class PendingTaskDto(_FrozenDto):
    task_type: TaskType
    task_id: int
    title: str
    deadline: datetime
    hours_remaining: float
    urgency_level: str
    action_url: str


class PushPublicKeyDto(_FrozenDto):
    public_key: str


class PushSubscriptionKeysDto(_FrozenDto):
    p256dh: str
    auth: str


class PushSubscriptionRequestDto(_FrozenDto):
    endpoint: str
    keys: PushSubscriptionKeysDto
    user_agent: str | None = None


class PushSubscriptionResponseDto(_FrozenDto):
    subscription_id: int
    is_active: bool = True


class UnregisterPushSubscriptionRequestDto(_FrozenDto):
    endpoint: str


class TestPushResponseDto(_FrozenDto):
    sent_count: int
    failed_count: int


__all__ = [
    "NotificationDto",
    "PendingTaskDto",
    "PushPublicKeyDto",
    "PushSubscriptionKeysDto",
    "PushSubscriptionRequestDto",
    "PushSubscriptionResponseDto",
    "ReminderScanDetailDto",
    "TestPushResponseDto",
    "TriggerReminderScanResponseDto",
    "UnreadCountDto",
    "UnregisterPushSubscriptionRequestDto",
    "to_notification_dto",
]
