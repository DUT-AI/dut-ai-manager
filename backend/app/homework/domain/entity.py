"""Compatibility re-export surface for the homework domain.

The homework domain was split by sub-domain into ``submission_type``,
``exercise``, ``submission``, ``evaluation_rules`` and ``homework``.
This module only re-exports those public names so existing imports keep
working; prefer importing from the specific sub-domain module.
"""

from app.homework.domain.evaluation_rules import (
    build_uncompleted_items,
    determine_coding_status,
    evaluate_coding_part,
    evaluate_completion,
    evaluate_game_part,
    evaluate_single_exercise,
    resolve_overall_status,
)
from app.homework.domain.exercise import HomeworkAssignee, HomeworkExercise
from app.homework.domain.homework import Homework
from app.homework.domain.submission import (
    CodingHomeworkSubmission,
    GameHomeworkSubmission,
    HomeworkSubmission,
)
from app.homework.domain.submission_type import SubmissionType

__all__ = [
    "CodingHomeworkSubmission",
    "GameHomeworkSubmission",
    "Homework",
    "HomeworkAssignee",
    "HomeworkExercise",
    "HomeworkSubmission",
    "SubmissionType",
    "build_uncompleted_items",
    "determine_coding_status",
    "evaluate_coding_part",
    "evaluate_completion",
    "evaluate_game_part",
    "evaluate_single_exercise",
    "resolve_overall_status",
]
