"""Meeting domain package.

Re-exports core domain entities, events, domain services, and value objects.
"""

from app.meeting.domain.attendance_policy import AttendancePolicy
from app.meeting.domain.constants import (
    MEETING_ATTENDANCE_CHECK_DELAY_DAYS,
    MEETING_EVALUATION_DEADLINE_HOURS,
    MEETING_EVALUATION_SCAN_WINDOW_DAYS,
)
from app.meeting.domain.evaluation import (
    EvaluationCriteria,
    EvaluationCriteriaCode,
    EvaluationCriterion,
    EvaluationScoreItem,
    MeetingEvaluation,
    MeetingOverallEvaluation,
)
from app.meeting.domain.events import (
    MeetingAbsenceDetected,
    MeetingCreated,
    MeetingUpdated,
    ParticipantAbsenceRecorded,
    ParticipantCheckedIn,
    ParticipantCheckedOut,
    ParticipantLateRecorded,
)
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceFinalizationResult,
    AttendanceStatus,
    CapacityMonitor,
    CapacityStatus,
    CheckInMethod,
    CriteriaBreakdownSummary,
    EvaluationGroupSummary,
    EvaluationType,
    ParticipantRole,
    PunctualityStatus,
    UserRef,
)

__all__ = [
    "AttendanceFinalizationResult",
    "AttendancePolicy",
    "AttendanceStatus",
    "CapacityMonitor",
    "CapacityStatus",
    "CheckInMethod",
    "CriteriaBreakdownSummary",
    "EvaluationCriteria",
    "EvaluationCriteriaCode",
    "EvaluationCriterion",
    "EvaluationGroupSummary",
    "EvaluationScoreItem",
    "EvaluationType",
    "MEETING_ATTENDANCE_CHECK_DELAY_DAYS",
    "MEETING_EVALUATION_DEADLINE_HOURS",
    "MEETING_EVALUATION_SCAN_WINDOW_DAYS",
    "Meeting",
    "MeetingAbsenceDetected",
    "MeetingCreated",
    "MeetingEvaluation",
    "MeetingOverallEvaluation",
    "MeetingParticipant",
    "MeetingUpdated",
    "ParticipantAbsenceRecorded",
    "ParticipantCheckedIn",
    "ParticipantCheckedOut",
    "ParticipantLateRecorded",
    "ParticipantRole",
    "PunctualityStatus",
    "UserRef",
]
