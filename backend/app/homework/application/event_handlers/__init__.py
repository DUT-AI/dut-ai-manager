"""Homework outbox event handlers."""

from app.homework.application.event_handlers.on_homework_assigned import (
    OnHomeworkAssignedNotificationHandler,
)

__all__ = ["OnHomeworkAssignedNotificationHandler"]
