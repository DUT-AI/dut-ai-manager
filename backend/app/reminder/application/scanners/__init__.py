"""Reminder task scanners."""

from app.reminder.application.scanners.base_scanner import (
    BaseTaskScanner,
    ScannedCandidateTask,
    calculate_matching_stages,
)
from app.reminder.application.scanners.duty_scanner import DutyTaskScanner
from app.reminder.application.scanners.homework_scanner import HomeworkTaskScanner
from app.reminder.application.scanners.meeting_evaluation_scanner import (
    MeetingEvaluationTaskScanner,
)
from app.reminder.application.scanners.upcoming_meeting_scanner import (
    UpcomingMeetingTaskScanner,
)

__all__ = [
    "BaseTaskScanner",
    "DutyTaskScanner",
    "HomeworkTaskScanner",
    "MeetingEvaluationTaskScanner",
    "ScannedCandidateTask",
    "UpcomingMeetingTaskScanner",
    "calculate_matching_stages",
]
