"""Bonus point outbox event handlers."""

from app.bonus_point.application.event_handlers.on_bonus_point_notification import (
    OnBonusPointNotificationHandler,
)

__all__ = ["OnBonusPointNotificationHandler"]
