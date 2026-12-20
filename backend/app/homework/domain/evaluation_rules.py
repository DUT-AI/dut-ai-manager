"""Pure completion-rule functions (SSOT) for the homework sub-domain.

These were previously private static helpers on the ``Homework`` aggregate.
They are stateless rules: they only consume submissions, exercises, deadlines
and a reference instant, so they live outside the aggregate.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.homework.domain.exercise import HomeworkExercise
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.value_objects import (
    CompletionStatus,
    ExerciseEvaluation,
    SubmissionEvaluation,
    TimelinessStatus,
)
from app.shared.domain.datetime_types import ensure_utc

COMPLETED_CODING_STATUSES: frozenset[str] = frozenset(
    {"GRADED", "COMPLETED", "EVALUATED", "PASSED", "ACCEPTED"}
)
CODING_PASSING_SCORE: float = 7.0

__all__ = [
    "CODING_PASSING_SCORE",
    "COMPLETED_CODING_STATUSES",
    "build_uncompleted_items",
    "determine_coding_status",
    "evaluate_coding_part",
    "evaluate_coding_submission_passed",
    "evaluate_completion",
    "evaluate_game_part",
    "evaluate_game_submission_passed",
    "evaluate_single_exercise",
    "resolve_overall_status",
]


def evaluate_coding_submission_passed(
    grading_status: str | None,
    score: float | None,
) -> bool:
    """SSOT fail-closed policy for a single Coding submission attempt."""
    if not grading_status or score is None:
        return False
    normalized = grading_status.strip().upper()
    return normalized in COMPLETED_CODING_STATUSES and score >= CODING_PASSING_SCORE


def evaluate_game_submission_passed(
    *,
    is_completed: bool,
    answered_count: int,
    total_questions: int,
    is_game_over: bool,
    remaining_lives: int | None = None,
) -> bool:
    """SSOT fail-closed policy for a single Game session attempt."""
    if not is_completed:
        return False
    if total_questions <= 0 or answered_count < total_questions:
        return False
    if is_game_over:
        return False
    return remaining_lives is None or remaining_lives > 0


def evaluate_completion(
    *,
    has_coding: bool,
    has_game: bool,
    submissions: list[HomeworkSubmission],
    required_exercises: list[HomeworkExercise] | None = None,
    deadline: datetime | None = None,
    reference_time: datetime | None = None,
) -> SubmissionEvaluation:
    """Evaluate the two-dimensional status (CompletionStatus x TimelinessStatus)."""
    if not has_coding and not has_game:
        has_coding = True

    now = ensure_utc(reference_time) if reference_time else datetime.now(UTC)
    dl = ensure_utc(deadline) if deadline is not None else None

    active_exercises = sorted(
        [ex for ex in (required_exercises or []) if ex.is_active],
        key=lambda x: (x.order_index, x.exercise_id),
    )

    (
        coding_exercises_eval,
        total_coding_required,
        total_coding_completed,
        coding_status,
        coding_submitted,
        coding_is_late,
        coding_first_completed_at,
    ) = evaluate_coding_part(has_coding, submissions, active_exercises, dl, now)

    (
        game_submitted,
        game_is_late,
        game_first_passed_at,
        game_best_score,
    ) = evaluate_game_part(has_game, submissions, dl)

    uncompleted = build_uncompleted_items(
        has_coding,
        coding_submitted,
        total_coding_required,
        total_coding_completed,
        has_game,
        game_submitted,
    )

    all_completed = (not has_coding or coding_submitted) and (
        not has_game or game_submitted
    )
    completion_status, timeliness_status, completed_at = resolve_overall_status(
        all_completed=all_completed,
        has_coding=has_coding,
        has_game=has_game,
        total_coding_completed=total_coding_completed,
        game_submitted=game_submitted,
        coding_is_late=coding_is_late,
        game_is_late=game_is_late,
        coding_first_completed_at=coding_first_completed_at,
        game_first_passed_at=game_first_passed_at,
        dl=dl,
        now=now,
    )

    return SubmissionEvaluation(
        completion_status=completion_status,
        timeliness_status=timeliness_status,
        is_submitted=completion_status == CompletionStatus.COMPLETED,
        is_completed_on_time=(
            completion_status == CompletionStatus.COMPLETED
            and timeliness_status == TimelinessStatus.ON_TIME
        ),
        is_late=timeliness_status == TimelinessStatus.LATE,
        is_overdue=timeliness_status == TimelinessStatus.OVERDUE,
        completed_at=completed_at,
        coding_submitted=coding_submitted,
        coding_is_late=coding_is_late,
        coding_status=coding_status,
        total_coding_required=total_coding_required,
        total_coding_completed=total_coding_completed,
        coding_exercises=coding_exercises_eval,
        game_submitted=game_submitted,
        game_is_late=game_is_late,
        game_first_passed_at=game_first_passed_at,
        game_best_score=game_best_score,
        uncompleted_items=uncompleted,
    )


def evaluate_coding_part(
    has_coding: bool,
    submissions: list[HomeworkSubmission],
    active_exercises: list[HomeworkExercise],
    dl: datetime | None,
    now: datetime,
) -> tuple[list[ExerciseEvaluation], int, int, str, bool, bool, datetime | None]:
    if not has_coding:
        return [], 0, 0, "COMPLETED", True, False, None

    if not active_exercises:
        return [], 0, 0, "NOT_SUBMITTED", False, False, None

    coding_subs_by_ex: dict[str, list[HomeworkSubmission]] = {}
    for sub in submissions:
        if sub.is_coding and sub.exercise_id:
            coding_subs_by_ex.setdefault(str(sub.exercise_id), []).append(sub)

    coding_evals = [
        evaluate_single_exercise(ex, coding_subs_by_ex.get(ex.exercise_id, []), dl, now)
        for ex in active_exercises
    ]
    total_req = len(active_exercises)
    total_done = sum(1 for e in coding_evals if e.is_passed)
    coding_status = determine_coding_status(total_done, total_req)
    coding_submitted = coding_status == "COMPLETED"

    first_completed_at: datetime | None = None
    coding_is_late = False
    if coding_submitted:
        passed_ts = [
            e.first_passed_at for e in coding_evals if e.first_passed_at is not None
        ]
        first_completed_at = max(passed_ts) if passed_ts else None
        coding_is_late = any(e.is_late for e in coding_evals)

    return (
        coding_evals,
        total_req,
        total_done,
        coding_status,
        coding_submitted,
        coding_is_late,
        first_completed_at,
    )


def evaluate_single_exercise(
    ex: HomeworkExercise,
    ex_subs: list[HomeworkSubmission],
    dl: datetime | None,
    now: datetime,
) -> ExerciseEvaluation:
    passed_subs = [s for s in ex_subs if s.is_passed]
    is_ex_passed = len(passed_subs) > 0
    first_passed_at = (
        min(ensure_utc(s.submitted_at) for s in passed_subs) if passed_subs else None
    )
    latest_submitted_at = (
        max(ensure_utc(s.submitted_at) for s in ex_subs) if ex_subs else None
    )
    scores = [s.score for s in ex_subs if s.score is not None]
    best_score = max(scores) if scores else None

    if is_ex_passed:
        ex_is_late = (
            first_passed_at > dl
            if (dl is not None and first_passed_at is not None)
            else False
        )
    else:
        ex_is_late = dl is not None and now > dl

    return ExerciseEvaluation(
        exercise_id=ex.exercise_id,
        title=ex.title,
        order_index=ex.order_index,
        is_submitted=len(ex_subs) > 0,
        is_passed=is_ex_passed,
        first_passed_at=first_passed_at,
        latest_submitted_at=latest_submitted_at,
        best_score=best_score,
        attempt_count=len(ex_subs),
        is_late=ex_is_late,
    )


def evaluate_game_part(
    has_game: bool,
    submissions: list[HomeworkSubmission],
    dl: datetime | None,
) -> tuple[bool, bool, datetime | None, float | None]:
    if not has_game:
        return True, False, None, None
    passed_game = [s for s in submissions if s.is_game and s.is_passed]
    if not passed_game:
        return False, False, None, None
    first_at = min(ensure_utc(s.submitted_at) for s in passed_game)
    scores = [s.score for s in passed_game if s.score is not None]
    best_score = max(scores) if scores else None
    is_late = first_at > dl if dl is not None else False
    return True, is_late, first_at, best_score


def build_uncompleted_items(
    has_coding: bool,
    coding_submitted: bool,
    total_coding_required: int,
    total_coding_completed: int,
    has_game: bool,
    game_submitted: bool,
) -> list[str]:
    uncompleted: list[str] = []
    if has_coding and not coding_submitted:
        if total_coding_required > 1 and total_coding_completed > 0:
            uncompleted.append(
                f"Còn {total_coding_required - total_coding_completed}/{total_coding_required} bài tập Coding"
            )
        else:
            uncompleted.append("Bài tập Coding")
    if has_game and not game_submitted:
        uncompleted.append("Trắc nghiệm Game")
    return uncompleted


def resolve_overall_status(
    *,
    all_completed: bool,
    has_coding: bool,
    has_game: bool,
    total_coding_completed: int,
    game_submitted: bool,
    coding_is_late: bool,
    game_is_late: bool,
    coding_first_completed_at: datetime | None,
    game_first_passed_at: datetime | None,
    dl: datetime | None,
    now: datetime,
) -> tuple[CompletionStatus, TimelinessStatus, datetime | None]:
    if all_completed:
        timestamps = [
            ts
            for ts in (
                coding_first_completed_at if has_coding else None,
                game_first_passed_at if has_game else None,
            )
            if ts is not None
        ]
        completed_at = max(timestamps) if timestamps else None
        is_any_late = (has_coding and coding_is_late) or (has_game and game_is_late)
        return (
            CompletionStatus.COMPLETED,
            TimelinessStatus.LATE if is_any_late else TimelinessStatus.ON_TIME,
            completed_at,
        )

    has_any_progress = (has_coding and total_coding_completed > 0) or (
        has_game and game_submitted
    )
    completion_status = (
        CompletionStatus.IN_PROGRESS
        if has_any_progress
        else CompletionStatus.NOT_STARTED
    )
    timeliness_status = (
        TimelinessStatus.OVERDUE
        if (dl is not None and now > dl)
        else TimelinessStatus.UPCOMING
    )
    return completion_status, timeliness_status, None


def determine_coding_status(completed_count: int, total_required: int) -> str:
    """Domain Rule: Quy tắc phân loại trạng thái hoàn thành coding."""
    if total_required <= 0:
        return "COMPLETED" if completed_count > 0 else "NOT_SUBMITTED"
    if completed_count >= total_required:
        return "COMPLETED"
    if completed_count > 0:
        return "PARTIALLY_SUBMITTED"
    return "NOT_SUBMITTED"
