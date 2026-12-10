"""Domain entities re-export module.

All entities have been partitioned into dedicated domain files:
- `meeting.py`: Meeting aggregate root
- `participant.py`: MeetingParticipant entity & attendance methods
- `attendance_policy.py`: AttendancePolicy stateless Domain Service
- `evaluation.py`: MeetingEvaluation, MeetingOverallEvaluation, EvaluationScoreItem
- `value_objects.py`: UserRef, AttendanceStatus, PunctualityStatus, CheckInMethod, etc.
"""

from app.meeting.domain.attendance_policy import AttendancePolicy
from app.meeting.domain.evaluation import (
    EvaluationScoreItem,
    MeetingEvaluation,
    MeetingOverallEvaluation,
)
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceFinalizationResult,
    AttendanceStatus,
    CheckInMethod,
    EvaluationType,
    ParticipantRole,
    PunctualityStatus,
    UserRef,
)

__all__ = [
    "AttendanceFinalizationResult",
    "AttendancePolicy",
    "AttendanceStatus",
    "CheckInMethod",
    "EvaluationScoreItem",
    "EvaluationType",
    "Meeting",
    "MeetingEvaluation",
    "MeetingOverallEvaluation",
    "MeetingParticipant",
    "ParticipantRole",
    "PunctualityStatus",
    "UserRef",
]
