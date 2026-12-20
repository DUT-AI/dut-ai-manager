"""Submission sub-domain: immutable submission attempts and typed variants."""

from __future__ import annotations

from datetime import datetime

from app.homework.domain.submission_type import SubmissionType
from app.homework.domain.value_objects import (
    CodingSubmissionDetails,
    GameSubmissionDetails,
)
from app.shared.domain.base_entity import BaseEntity

__all__ = [
    "CodingHomeworkSubmission",
    "GameHomeworkSubmission",
    "HomeworkSubmission",
]


class HomeworkSubmission(BaseEntity):
    """Base domain model representing an immutable student homework submission attempt."""

    homework_id: int
    user_id: int
    submission_type: SubmissionType
    submitted_at: datetime
    is_passed: bool = False
    details: CodingSubmissionDetails | GameSubmissionDetails | None = None
    exercise_id: str | None = None
    external_submission_id: str | None = None
    exercise_title: str | None = None
    score: float | None = None
    attempt_number: int = 1

    @property
    def is_coding(self) -> bool:
        return self.submission_type == SubmissionType.CODING

    @property
    def is_game(self) -> bool:
        return self.submission_type == SubmissionType.GAME

    @classmethod
    def create_coding(
        cls,
        homework_id: int,
        user_id: int,
        exercise_id: str,
        submitted_at: datetime,
        exercise_title: str | None = None,
        score: float | None = None,
        attempt_number: int = 1,
        is_passed: bool = False,
        details: CodingSubmissionDetails | dict[str, object] | None = None,
        external_submission_id: str | None = None,
        id: int | None = None,
    ) -> CodingHomeworkSubmission:
        """Factory method to create a strict, strongly-typed Coding submission."""
        if isinstance(details, dict):
            parsed_details: CodingSubmissionDetails | None = (
                CodingSubmissionDetails.model_validate(details)
            )
        else:
            parsed_details = details
        resolved_ext_id = external_submission_id or (
            parsed_details.submission_id if parsed_details else None
        )
        return CodingHomeworkSubmission(
            id=id,
            homework_id=homework_id,
            user_id=user_id,
            submission_type=SubmissionType.CODING,
            exercise_id=exercise_id,
            external_submission_id=str(resolved_ext_id) if resolved_ext_id else None,
            exercise_title=exercise_title,
            score=score,
            attempt_number=attempt_number,
            submitted_at=submitted_at,
            is_passed=is_passed,
            details=parsed_details,
        )

    @classmethod
    def create_game(
        cls,
        homework_id: int,
        user_id: int,
        submitted_at: datetime,
        score: float | None = None,
        attempt_number: int = 1,
        is_passed: bool = False,
        details: GameSubmissionDetails | dict[str, object] | None = None,
        external_submission_id: str | None = None,
        id: int | None = None,
    ) -> GameHomeworkSubmission:
        """Factory method to create a Game quiz submission."""
        if isinstance(details, dict):
            parsed_details: GameSubmissionDetails | None = (
                GameSubmissionDetails.model_validate(details)
            )
        else:
            parsed_details = details
        resolved_ext_id = external_submission_id or (
            parsed_details.session_id if parsed_details else None
        )
        return GameHomeworkSubmission(
            id=id,
            homework_id=homework_id,
            user_id=user_id,
            submission_type=SubmissionType.GAME,
            external_submission_id=str(resolved_ext_id) if resolved_ext_id else None,
            score=score,
            attempt_number=attempt_number,
            submitted_at=submitted_at,
            is_passed=is_passed,
            details=parsed_details,
        )


class CodingHomeworkSubmission(HomeworkSubmission):
    """
    Domain model for a specific coding exercise submission.
    `exercise_id` is mandatory (non-null) to guarantee exact exercise tracking.
    """

    submission_type: SubmissionType = SubmissionType.CODING
    exercise_id: str
    exercise_title: str | None = None
    score: float | None = None
    attempt_number: int = 1


class GameHomeworkSubmission(HomeworkSubmission):
    """Domain model for an interactive quiz game session attempt."""

    submission_type: SubmissionType = SubmissionType.GAME
    score: float | None = None
    attempt_number: int = 1
