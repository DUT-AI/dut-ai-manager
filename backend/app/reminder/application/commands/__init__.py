"""Reminder command handlers."""

from app.reminder.application.commands.clean_expired_notifications import (
    CleanExpiredNotificationsCommandHandler,
)
from app.reminder.application.commands.delete_all_read_notifications import (
    DeleteAllReadNotificationsCommandHandler,
)
from app.reminder.application.commands.delete_notification import (
    DeleteNotificationCommandHandler,
)
from app.reminder.application.commands.mark_all_notifications_read import (
    MarkAllNotificationsReadCommandHandler,
)
from app.reminder.application.commands.mark_notification_read import (
    MarkNotificationReadCommandHandler,
)
from app.reminder.application.commands.register_push_subscription import (
    RegisterPushSubscriptionCommandHandler,
)
from app.reminder.application.commands.scan_and_send_reminders import (
    ScanAndSendRemindersCommandHandler,
)
from app.reminder.application.commands.send_web_push import (
    SendWebPushCommandHandler,
)
from app.reminder.application.commands.unregister_push_subscription import (
    UnregisterPushSubscriptionCommandHandler,
)

__all__ = [
    "CleanExpiredNotificationsCommandHandler",
    "DeleteAllReadNotificationsCommandHandler",
    "DeleteNotificationCommandHandler",
    "MarkAllNotificationsReadCommandHandler",
    "MarkNotificationReadCommandHandler",
    "RegisterPushSubscriptionCommandHandler",
    "ScanAndSendRemindersCommandHandler",
    "SendWebPushCommandHandler",
    "UnregisterPushSubscriptionCommandHandler",
]
