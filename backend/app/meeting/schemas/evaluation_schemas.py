"""Frozen Pydantic V2 schemas for meeting evaluations."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from app.meeting.domain.value_objects import (
    CriteriaBreakdownSummary,
    EvaluationCriterion,
    UserRef,
)

from .meeting_schemas import UserRefDto

if TYPE_CHECKING:
    from app.meeting.domain.evaluation import (
        MeetingEvaluation,
        MeetingOverallEvaluation,
    )
    from app.user.contracts import UserSummaryDto


def _ref_for(
    user_id: int,
    users: Mapping[int, UserSummaryDto] | None,
    fallback: UserRef | None = None,
) -> UserRefDto | None:
    if users and user_id in users:
        summary = users[user_id]
        return UserRefDto(
            id=user_id, name=summary.name, avatar_url=summary.avatar_url
        )
    if fallback is not None:
        return UserRefDto(
            id=user_id,
            name=fallback.name,
            avatar_url=fallback.avatar_url,
        )
    return None


class EvaluationScoreItemDto(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    criteria_code: str
    criteria_name: str
    criteria_description: str
    score: int = Field(..., ge=1, le=5)


class EvaluationScoreItemSubmitDto(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    criteria_code: str
    score: int = Field(..., ge=1, le=5)


class SubmitMeetingOverallEvaluationRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    scores: list[EvaluationScoreItemSubmitDto] = Field(..., min_length=1)
    general_feedback: str | None = Field(None, max_length=2000)


class MeetingOverallEvaluationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    meeting_id: int
    trainer_id: int
    scores: list[EvaluationScoreItemDto]
    average_score: float
    general_feedback: str | None = None
    trainer: UserRefDto | None = None
    created_at: datetime

    @classmethod
    def from_domain(
        cls,
        e: MeetingOverallEvaluation,
        users: Mapping[int, UserSummaryDto] | None = None,
    ) -> MeetingOverallEvaluationResponse:
        scores_dtos: list[EvaluationScoreItemDto] = []
        for s in e.scores:
            criterion = EvaluationCriterion.from_code(s.criteria_code)
            scores_dtos.append(
                EvaluationScoreItemDto(
                    criteria_code=s.criteria_code,
                    criteria_name=criterion.name,
                    criteria_description=criterion.description,
                    score=s.score,
                )
            )
        trainer_dto = _ref_for(e.trainer_id, users, e.trainer)
        return cls(
            id=e.id or 0,
            meeting_id=e.meeting_id,
            trainer_id=e.trainer_id,
            scores=scores_dtos,
            average_score=e.average_score,
            general_feedback=e.general_feedback,
            trainer=trainer_dto,
            created_at=e.created_at or datetime.now(UTC),
        )


class TraineeSubmitEvaluationRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    target_user_id: int | None = None
    is_anonymous: bool = False
    scores: list[EvaluationScoreItemSubmitDto] = Field(..., min_length=1)
    feedback_text: str | None = Field(None, max_length=2000)


class EvaluationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    meeting_id: int
    reviewer_id: int | None = None
    target_user_id: int
    evaluation_type: str
    is_anonymous: bool = False
    scores: list[EvaluationScoreItemDto]
    average_score: float
    feedback_text: str | None = None
    reviewer: UserRefDto | None = None
    target_user: UserRefDto | None = None
    created_at: datetime

    @classmethod
    def from_domain(
        cls,
        e: MeetingEvaluation,
        current_user_id: int | None = None,
        users: Mapping[int, UserSummaryDto] | None = None,
    ) -> EvaluationResponse:
        scores_dtos: list[EvaluationScoreItemDto] = []
        for s in e.scores:
            criterion = EvaluationCriterion.from_code(s.criteria_code)
            scores_dtos.append(
                EvaluationScoreItemDto(
                    criteria_code=s.criteria_code,
                    criteria_name=criterion.name,
                    criteria_description=criterion.description,
                    score=s.score,
                )
            )

        is_anon = e.is_anonymous
        is_owner = current_user_id is not None and e.reviewer_id == current_user_id

        reviewer_dto = None
        if not is_anon or is_owner:
            reviewer_dto = _ref_for(e.reviewer_id, users, e.reviewer)

        masked_reviewer_id = None if (is_anon and not is_owner) else e.reviewer_id
        target_dto = _ref_for(e.target_user_id, users, e.target_user)

        return cls(
            id=e.id or 0,
            meeting_id=e.meeting_id,
            reviewer_id=masked_reviewer_id,
            target_user_id=e.target_user_id,
            evaluation_type=e.evaluation_type.value,
            is_anonymous=is_anon,
            scores=scores_dtos,
            average_score=e.average_score,
            feedback_text=e.feedback_text,
            reviewer=reviewer_dto,
            target_user=target_dto,
            created_at=e.created_at or datetime.now(UTC),
        )


class CriteriaAverageScoreDto(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    criteria_code: str
    criteria_name: str
    criteria_description: str
    average_score: float
    count: int
    evaluation_type: str | None = None

    @classmethod
    def from_summary(
        cls, summary: CriteriaBreakdownSummary
    ) -> CriteriaAverageScoreDto:
        return cls(
            criteria_code=summary.criteria_code,
            criteria_name=summary.criteria_name,
            criteria_description=summary.criteria_description,
            average_score=summary.average_score,
            count=summary.count,
            evaluation_type=summary.evaluation_type.value,
        )


class MeetingEvaluationSummaryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    meeting_id: int
    total_evaluations: int
    overall_average_score: float
    criteria_breakdown: list[CriteriaAverageScoreDto]
    evaluations: list[EvaluationResponse]
    total_trainer_evaluations: int = 0
    total_trainee_evaluations: int = 0
    trainer_average_score: float | None = None
    trainee_average_score: float | None = None
    my_evaluation: EvaluationResponse | None = None
    overall_evaluation: MeetingOverallEvaluationResponse | None = None


__all__ = [
    "CriteriaAverageScoreDto",
    "EvaluationResponse",
    "EvaluationScoreItemDto",
    "EvaluationScoreItemSubmitDto",
    "MeetingEvaluationSummaryResponse",
    "MeetingOverallEvaluationResponse",
    "SubmitMeetingOverallEvaluationRequest",
    "TraineeSubmitEvaluationRequest",
]
