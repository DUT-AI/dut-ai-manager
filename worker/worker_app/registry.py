"""Outbox event handler registry for the standalone Worker."""

from __future__ import annotations

from typing import Protocol

from app.auth.application.event_handlers import (
    OnAccountCreatedNotificationHandler,
    OnPasswordResetNotificationHandler,
    OnUserRegisteredHandler,
)
from app.billing.application.event_handlers import OnInvoiceNotificationHandler
from app.bonus_point.application.event_handlers import (
    OnBonusPointNotificationHandler,
)
from app.duty.application.event_handlers import (
    OnDutyScheduledNotificationHandler,
    OnMeetingScheduleUpdatedDutyHandler,
    OnTraineeEnrolledDutyHandler,
)
from app.homework.application.event_handlers import (
    OnHomeworkAssignedNotificationHandler,
)
from app.meeting.application.event_handlers import (
    OnMeetingCreatedNotificationHandler,
)
from app.permission_request.application.event_handlers import (
    OnPermissionStatusNotificationHandler,
)
from app.shared.domain.outbox import OutboxEventRecord
from app.violation.application.event_handlers import (
    OnViolationNotificationHandler,
    OnViolationSourceDetectedHandler,
)


class OutboxEventHandler(Protocol):
    """Async handler for one immutable outbox event."""

    async def handle(self, event: OutboxEventRecord) -> None: ...


class OutboxHandlerRegistry:
    """Map stable ``event_type`` values to their async handler classes."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[type[OutboxEventHandler]]] = {}

    def register(
        self, event_type: str, handler_cls: type[OutboxEventHandler]
    ) -> None:
        """Register ``handler_cls`` for ``event_type`` (idempotent)."""
        handlers = self._handlers.setdefault(event_type, [])
        if handler_cls not in handlers:
            handlers.append(handler_cls)

    def get_handlers(
        self, event_type: str
    ) -> tuple[type[OutboxEventHandler], ...]:
        """Return every handler registered for ``event_type``."""
        return tuple(self._handlers.get(event_type, ()))

    def clear(self) -> None:
        """Remove every registered handler (test isolation helper)."""
        self._handlers.clear()


def build_registry() -> OutboxHandlerRegistry:
    """Build the handler registry for all migrated business modules."""
    registry = OutboxHandlerRegistry()
    registry.register("user.user_registered.v1", OnUserRegisteredHandler)
    registry.register(
        "auth.account_created.v1", OnAccountCreatedNotificationHandler
    )
    registry.register(
        "auth.password_reset_requested.v1",
        OnPasswordResetNotificationHandler,
    )
    registry.register(
        "meeting.trainee_enrolled.v1", OnTraineeEnrolledDutyHandler
    )
    registry.register(
        "meeting.schedule_updated.v1", OnMeetingScheduleUpdatedDutyHandler
    )
    registry.register(
        "duty.scheduled.v1", OnDutyScheduledNotificationHandler
    )
    registry.register(
        "meeting.created.v1", OnMeetingCreatedNotificationHandler
    )
    registry.register(
        "homework.assigned.v1", OnHomeworkAssignedNotificationHandler
    )
    registry.register(
        "meeting.unexcused_absence_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "meeting.unexcused_late_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "meeting.evaluation_overdue.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "homework.overdue_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "duty.overdue_detected.v1",
        OnViolationSourceDetectedHandler,
    )
    registry.register(
        "permission_request.submitted.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "permission_request.approved.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "permission_request.rejected.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "permission_request.cancelled.v1",
        OnPermissionStatusNotificationHandler,
    )
    registry.register(
        "violation.charged.v1", OnViolationNotificationHandler
    )
    registry.register(
        "violation.waived.v1", OnViolationNotificationHandler
    )
    registry.register(
        "bonus_point.awarded.v1", OnBonusPointNotificationHandler
    )
    registry.register(
        "bonus_point.reversed.v1", OnBonusPointNotificationHandler
    )
    registry.register(
        "billing.invoice_created.v1", OnInvoiceNotificationHandler
    )
    registry.register(
        "billing.invoice_paid.v1", OnInvoiceNotificationHandler
    )
    return registry


__all__ = [
    "OutboxEventHandler",
    "OutboxHandlerRegistry",
    "build_registry",
]
