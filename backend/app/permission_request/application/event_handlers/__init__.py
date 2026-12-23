"""Permission request outbox event handlers."""

from app.permission_request.application.event_handlers.on_permission_status_notification import (
    OnPermissionStatusNotificationHandler,
)

__all__ = ["OnPermissionStatusNotificationHandler"]
