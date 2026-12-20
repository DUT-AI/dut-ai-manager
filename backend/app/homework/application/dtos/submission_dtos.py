"""Frozen submission/webhook DTOs for the homework application layer."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, field_validator, model_validator

from app.homework.application.dtos.common import (
    ExerciseSummaryDTO,
    _FrozenModel,
)
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.submission_type import SubmissionType
from app.homework.domain.value_objects import (
    CodingScoreDetail,
    CodingSubmissionDetails,
    CompletionStatus,
    GameSubmissionDetails,
    TimelinessStatus,
)
from app.shared.domain.datetime_types import UtcDateTime


class StudentExerciseStatusDTO(_FrozenModel):
    exercise_id: str
    exercise_title: str
    is_submitted: bool = False
    is_passed: bool = False
    score: float | None = None
    attempt_number: int = 0
    submitted_at: str | None = None
    is_late: bool = False


class MyHomeworkExerciseStatusDTO(_FrozenModel):
    exercise_id: str
    title: str
    order_index: int = 0
    is_submitted: bool = False
    is_passed: bool = False
    first_passed_at: datetime | None = None
    latest_submitted_at: datetime | None = None
    best_score: float | None = None
    attempt_count: int = 0
    is_late: bool = False


class StudentHomeworkDetailDTO(_FrozenModel):
    user_id: int
    name: str | None = None
    avatar_url: str | None = None
    completion_status: CompletionStatus = CompletionStatus.NOT_STARTED
    timeliness_status: TimelinessStatus = TimelinessStatus.UPCOMING
    completed_at: datetime | None = None
    deadline: datetime | None = None
    is_deadline_extended: bool = False
    total_coding_required: int = 0
    total_coding_completed: int = 0
    coding_status: str = "NOT_SUBMITTED"
    coding_is_late: bool = False
    coding_submitted_at: str | None = None
    coding_exercises: list[StudentExerciseStatusDTO] = Field(default_factory=list)
    game_is_submitted: bool = False
    game_is_late: bool = False
    game_submitted_at: str | None = None
    game_score: float | None = None


class UserSubmissionInfo(_FrozenModel):
    user_id: int
    name: str | None = None
    avatar_url: str | None = None
    is_late: bool = False
    submitted_at: str | None = None
    total_coding_required: int = 0
    total_coding_completed: int = 0
    coding_status: str = "NOT_SUBMITTED"
    coding_exercises: list[StudentExerciseStatusDTO] = Field(default_factory=list)


class CategorySubmissionStatus(_FrozenModel):
    submitted: list[UserSubmissionInfo] = Field(default_factory=list)
    not_submitted: list[UserSubmissionInfo] = Field(default_factory=list)


class HomeworkSubmissionStatusResponse(_FrozenModel):
    homework_deadline: datetime | None = None
    coding: CategorySubmissionStatus = Field(default_factory=CategorySubmissionStatus)
    game: CategorySubmissionStatus = Field(default_factory=CategorySubmissionStatus)
    total_completed_count: int = 0
    coding_exercises: list[ExerciseSummaryDTO] = Field(default_factory=list)
    students: list[StudentHomeworkDetailDTO] = Field(default_factory=list)


class HomeworkSubmissionDetailResponse(_FrozenModel):
    id: int
    homework_id: int
    user_id: int
    submission_type: SubmissionType
    exercise_id: str | None = None
    exercise_title: str | None = None
    score: float | None = None
    attempt_number: int = 1
    submitted_at: datetime | None = None
    is_passed: bool = False
    details: CodingSubmissionDetails | GameSubmissionDetails
    created_at: datetime | None = None

    @model_validator(mode="before")
    @classmethod
    def parse_typed_details(cls, data: Any) -> Any:
        if isinstance(data, HomeworkSubmission):
            sub_type = str(data.submission_type).upper()
            raw_details = data.details
            if isinstance(raw_details, (CodingSubmissionDetails, GameSubmissionDetails)):
                parsed_details = raw_details
            elif isinstance(raw_details, dict):
                parsed_details = (
                    GameSubmissionDetails(**raw_details)
                    if sub_type == "GAME"
                    else CodingSubmissionDetails(**raw_details)
                )
            else:
                parsed_details = (
                    GameSubmissionDetails()
                    if sub_type == "GAME"
                    else CodingSubmissionDetails()
                )
            return {
                "id": data.id,
                "homework_id": data.homework_id,
                "user_id": data.user_id,
                "submission_type": data.submission_type,
                "exercise_id": data.exercise_id,
                "exercise_title": data.exercise_title,
                "score": data.score,
                "attempt_number": data.attempt_number or 1,
                "submitted_at": data.submitted_at,
                "is_passed": data.is_passed,
                "details": parsed_details,
                "created_at": data.created_at,
            }
        if isinstance(data, dict):
            payload = dict(data)
            raw_details = payload.get("details")
            sub_type = str(payload.get("submission_type", "")).upper()
            if not isinstance(
                raw_details, (CodingSubmissionDetails, GameSubmissionDetails)
            ):
                detail_dict = raw_details if isinstance(raw_details, dict) else {}
                payload["details"] = (
                    GameSubmissionDetails(**detail_dict)
                    if sub_type == "GAME"
                    else CodingSubmissionDetails(**detail_dict)
                )
            return payload
        return data


class HomeworkWebhookResponse(_FrozenModel):
    status: str
    message: str | None = None
    reason: str | None = None
    submission_id: int | None = None
    homework_id: int | None = None
    user_id: int | None = None
    exercise_id: str | None = None


class HomeworkSubmissionWebhookIn(_FrozenModel):
    lesson_slug: str = ""
    user_id: int
    type: SubmissionType
    submitted_at: UtcDateTime
    exercise_id: str | None = None
    exercise_title: str | None = None
    submission_id: str | None = None
    attempt_number: int = 1
    grading_status: str | None = None
    score: float | None = None
    score_details: list[CodingScoreDetail] | str | None = None
    original_filename: str | None = None
    details: CodingSubmissionDetails | GameSubmissionDetails | None = None

    @field_validator("type", mode="before")
    @classmethod
    def parse_submission_type(cls, v: Any) -> SubmissionType:
        if isinstance(v, SubmissionType):
            return v
        if isinstance(v, str):
            val = v.strip().upper()
            if val in SubmissionType.__members__:
                return SubmissionType[val]
        raise ValueError(f"Invalid submission type: {v}. Must be CODING or GAME")

    @model_validator(mode="before")
    @classmethod
    def parse_submission_details(cls, data: Any) -> Any:
        if isinstance(data, dict):
            payload = dict(data)
            raw_details = payload.get("details")
            sub_type = payload.get("type")
            if isinstance(sub_type, str):
                sub_type_str = sub_type.strip().upper()
            elif isinstance(sub_type, SubmissionType):
                sub_type_str = sub_type.value.upper()
            else:
                sub_type_str = "CODING"
            if raw_details is not None and not isinstance(
                raw_details, (CodingSubmissionDetails, GameSubmissionDetails)
            ):
                if isinstance(raw_details, dict):
                    payload["details"] = (
                        GameSubmissionDetails(**raw_details)
                        if sub_type_str == "GAME"
                        else CodingSubmissionDetails(**raw_details)
                    )
            return payload
        return data


__all__ = [
    "CategorySubmissionStatus",
    "HomeworkSubmissionDetailResponse",
    "HomeworkSubmissionStatusResponse",
    "HomeworkSubmissionWebhookIn",
    "HomeworkWebhookResponse",
    "MyHomeworkExerciseStatusDTO",
    "StudentExerciseStatusDTO",
    "StudentHomeworkDetailDTO",
    "UserSubmissionInfo",
]
