"""Meeting outbox event handlers."""

from app.meeting.application.event_handlers.on_meeting_created import (
    OnMeetingCreatedNotificationHandler,
)

__all__ = ["OnMeetingCreatedNotificationHandler"]
