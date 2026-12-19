"""Async repository ports for reminder notifications and push subscriptions."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from app.reminder.domain.entity import (
    Notification,
    NotificationCategory,
    PushSubscription,
    ReminderStage,
    TaskType,
)


class NotificationRepositoryPort(Protocol):
    async def add(self, notification: Notification) -> Notification: ...

    async def get_user_notifications(
        self,
        user_id: int,
        category: NotificationCategory | None = None,
        is_read: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]: ...

    async def get_unread_count(self, user_id: int) -> int: ...

    async def mark_as_read(
        self, notification_id: int, user_id: int
    ) -> Notification | None: ...

    async def mark_all_as_read(self, user_id: int) -> int: ...

    async def delete_by_id_and_user(
        self, notification_id: int, user_id: int
    ) -> bool: ...

    async def delete_read_by_user(self, user_id: int) -> int: ...

    async def delete_read_before(self, cutoff: datetime) -> int: ...

    async def has_reminder_been_sent(
        self,
        task_type: TaskType,
        task_id: int,
        user_id: int,
        stage: ReminderStage,
    ) -> bool: ...

    async def get_last_reminder_time(
        self,
        task_type: TaskType,
        task_id: int,
        user_id: int,
    ) -> datetime | None: ...

    async def record_reminder_notification(
        self, notification: Notification
    ) -> Notification: ...


class PushSubscriptionRepositoryPort(Protocol):
    async def save_or_update(
        self,
        user_id: int,
        endpoint: str,
        p256dh: str,
        auth: str,
        user_agent: str | None = None,
    ) -> PushSubscription: ...

    async def get_by_endpoint(self, endpoint: str) -> PushSubscription | None: ...

    async def get_active_by_user_id(
        self, user_id: int
    ) -> list[PushSubscription]: ...

    async def deactivate_endpoint(self, endpoint: str) -> bool: ...

    async def update_last_used(self, subscription_id: int) -> None: ...

    async def delete_endpoint(self, endpoint: str) -> bool: ...


__all__ = [
    "NotificationRepositoryPort",
    "PushSubscriptionRepositoryPort",
]
