"""Duty command handlers."""

from app.duty.application.commands.approve_duty import ApproveDutyCommandHandler
from app.duty.application.commands.check_overdue_duties import (
    CheckOverdueDutiesCommandHandler,
)
from app.duty.application.commands.create_duty import CreateDutyCommandHandler
from app.duty.application.commands.delete_duty import (
    DeleteDutyCommandHandler,
    RestoreDutyCommandHandler,
)
from app.duty.application.commands.reject_duty import RejectDutyCommandHandler
from app.duty.application.commands.submit_duty_evidence import (
    SubmitDutyEvidenceCommandHandler,
)
from app.duty.application.commands.toggle_duty_schedule import (
    ToggleDutyScheduleCommandHandler,
)
from app.duty.application.commands.update_duty import UpdateDutyCommandHandler

__all__ = [
    "ApproveDutyCommandHandler",
    "CheckOverdueDutiesCommandHandler",
    "CreateDutyCommandHandler",
    "DeleteDutyCommandHandler",
    "RejectDutyCommandHandler",
    "RestoreDutyCommandHandler",
    "SubmitDutyEvidenceCommandHandler",
    "ToggleDutyScheduleCommandHandler",
    "UpdateDutyCommandHandler",
]
