"""Homework domain package."""

from app.homework.domain.constants import HOMEWORK_VIOLATION_CHECK_DELAY_DAYS
from app.homework.domain.exercise import HomeworkAssignee, HomeworkExercise
from app.homework.domain.homework import Homework
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.submission_type import SubmissionType
from app.homework.domain.value_objects import (
    AssigneeUserInfo,
    CompletionStatus,
    DueHomeworkAssignment,
    SubmissionEvaluation,
    TimelinessStatus,
)

__all__ = [
    "AssigneeUserInfo",
    "CompletionStatus",
    "DueHomeworkAssignment",
    "HOMEWORK_VIOLATION_CHECK_DELAY_DAYS",
    "Homework",
    "HomeworkAssignee",
    "HomeworkAssigneeRepositoryPort",
    "HomeworkExercise",
    "HomeworkExerciseRepositoryPort",
    "HomeworkRepositoryPort",
    "HomeworkSubmission",
    "HomeworkSubmissionRepositoryPort",
    "SubmissionEvaluation",
    "SubmissionType",
    "TimelinessStatus",
]
