from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, Field


class AssigneeUserInfo(NamedTuple):
    user_id: int
    name: str
    avatar_url: str | None
    deadline: datetime


class CompletionStatus(StrEnum):
    """Mức độ hoàn thành bài tập (độc lập với tính đúng hạn)."""

    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class TimelinessStatus(StrEnum):
    """Tính đúng hạn so với hạn nộp cá nhân của học viên."""

    ON_TIME = "ON_TIME"
    LATE = "LATE"
    UPCOMING = "UPCOMING"
    OVERDUE = "OVERDUE"


class ExerciseEvaluation(BaseModel):
    """Kết quả đánh giá của một bài tập lập trình con bắt buộc đối với một học viên."""

    model_config = ConfigDict(frozen=True)

    exercise_id: str
    title: str
    order_index: int
    is_submitted: bool
    is_passed: bool
    first_passed_at: datetime | None = None
    latest_submitted_at: datetime | None = None
    best_score: float | None = None
    attempt_count: int = 0
    is_late: bool = False


class SubmissionEvaluation(BaseModel):
    """Kết quả đánh giá tổng hợp SSOT 2 chiều từ Homework.evaluate_submissions()."""

    model_config = ConfigDict(frozen=True)

    completion_status: CompletionStatus = CompletionStatus.NOT_STARTED
    timeliness_status: TimelinessStatus = TimelinessStatus.UPCOMING
    is_submitted: bool
    is_completed_on_time: bool = False
    is_late: bool = False
    is_overdue: bool
    completed_at: datetime | None = None

    coding_submitted: bool
    coding_is_late: bool = False
    coding_status: str = "NOT_SUBMITTED"
    total_coding_required: int = 0
    total_coding_completed: int = 0
    coding_exercises: list[ExerciseEvaluation] = Field(default_factory=list)

    game_submitted: bool
    game_is_late: bool = False
    game_first_passed_at: datetime | None = None
    game_best_score: float | None = None

    uncompleted_items: list[str] = Field(default_factory=list)


class DueHomeworkAssignment(BaseModel):
    model_config = ConfigDict(frozen=True)

    homework_id: int
    user_id: int
    homework_title: str
    deadline: datetime
    requires_coding: bool
    requires_game: bool
    slug: str = ""


class CodingScoreDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")

    criterion: str | None = None
    status: bool = True
    score: float | None = None
    message: str | None = None


class CodingSubmissionDetails(BaseModel):
    model_config = ConfigDict(frozen=True)

    submission_id: str | None = None
    original_filename: str | None = None
    grading_status: str | None = None
    status: str | None = None
    score_details: list[CodingScoreDetail] | str | None = None
    source: str = "webhook"


class GameSubmissionDetails(BaseModel):
    model_config = ConfigDict(frozen=True)

    session_id: str | None = None
    final_score: float | None = None
    gold: int = 0
    is_completed: bool = False
    answered_count: int = 0
    total_questions: int = 0
    correct_count: int = 0
    is_game_over: bool = False
    remaining_lives: int | None = None
    attempt_count: int = 1
    source: str = "webhook"
