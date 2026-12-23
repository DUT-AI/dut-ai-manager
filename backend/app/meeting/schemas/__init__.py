"""Meeting schemas package (frozen Pydantic V2 DTOs)."""

from .evaluation_schemas import (
    CriteriaAverageScoreDto,
    EvaluationResponse,
    EvaluationScoreItemDto,
    EvaluationScoreItemSubmitDto,
    MeetingEvaluationSummaryResponse,
    MeetingOverallEvaluationResponse,
    SubmitMeetingOverallEvaluationRequest,
    TraineeSubmitEvaluationRequest,
)
from .meeting_schemas import (
    MeetingCreate,
    MeetingDetailResponse,
    MeetingResponse,
    MeetingSeatAvailabilityDto,
    MeetingUpdate,
    UserRefDto,
)
from .participant_schemas import (
    BatchCheckInParticipantsRequest,
    CheckInWithCardRequest,
    CheckOutRequest,
    ParticipantResponse,
    UpdateParticipantStatusRequest,
)

__all__ = [
    "BatchCheckInParticipantsRequest",
    "CheckInWithCardRequest",
    "CheckOutRequest",
    "CriteriaAverageScoreDto",
    "EvaluationResponse",
    "EvaluationScoreItemDto",
    "EvaluationScoreItemSubmitDto",
    "MeetingCreate",
    "MeetingDetailResponse",
    "MeetingEvaluationSummaryResponse",
    "MeetingOverallEvaluationResponse",
    "MeetingResponse",
    "MeetingSeatAvailabilityDto",
    "MeetingUpdate",
    "ParticipantResponse",
    "SubmitMeetingOverallEvaluationRequest",
    "TraineeSubmitEvaluationRequest",
    "UpdateParticipantStatusRequest",
    "UserRefDto",
]
