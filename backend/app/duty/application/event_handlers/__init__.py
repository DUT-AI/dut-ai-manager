"""Duty outbox event handlers."""

from app.duty.application.event_handlers.on_duty_scheduled import (
    OnDutyScheduledNotificationHandler,
)
from app.duty.application.event_handlers.on_meeting_schedule_updated import (
    OnMeetingScheduleUpdatedDutyHandler,
)
from app.duty.application.event_handlers.on_trainee_enrolled import (
    OnTraineeEnrolledDutyHandler,
)

__all__ = [
    "OnDutyScheduledNotificationHandler",
    "OnMeetingScheduleUpdatedDutyHandler",
    "OnTraineeEnrolledDutyHandler",
]
