"""Reminder application layer."""

from app.reminder.application.commands import (
    CleanExpiredNotificationsCommandHandler,
    DeleteAllReadNotificationsCommandHandler,
    DeleteNotificationCommandHandler,
    MarkAllNotificationsReadCommandHandler,
    MarkNotificationReadCommandHandler,
    RegisterPushSubscriptionCommandHandler,
    ScanAndSendRemindersCommandHandler,
    SendWebPushCommandHandler,
    UnregisterPushSubscriptionCommandHandler,
)
from app.reminder.application.queries import (
    GetUnreadCountQueryHandler,
    ListMyNotificationsQueryHandler,
)

__all__ = [
    "CleanExpiredNotificationsCommandHandler",
    "DeleteAllReadNotificationsCommandHandler",
    "DeleteNotificationCommandHandler",
    "GetUnreadCountQueryHandler",
    "ListMyNotificationsQueryHandler",
    "MarkAllNotificationsReadCommandHandler",
    "MarkNotificationReadCommandHandler",
    "RegisterPushSubscriptionCommandHandler",
    "ScanAndSendRemindersCommandHandler",
    "SendWebPushCommandHandler",
    "UnregisterPushSubscriptionCommandHandler",
]
