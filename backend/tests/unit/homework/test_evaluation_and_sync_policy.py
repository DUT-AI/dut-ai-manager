"""Unit tests for US2: fail-closed SSOT is_passed evaluation, safe sync, and pre-overdue reconciliation."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import cast
from zoneinfo import ZoneInfo

import pytest

from app.homework.application.commands import (
    CheckOverdueHomeworkCommandHandler,
    RecordHomeworkSubmissionCommandHandler,
    SyncHomeworkFromQuizCommandHandler,
)
from app.homework.application.dtos import HomeworkSubmissionWebhookIn
from app.homework.domain.entity import Homework as HomeworkEntity
from app.homework.domain.entity import SubmissionType
from app.homework.domain.evaluation_rules import (
    evaluate_coding_submission_passed,
    evaluate_completion,
    evaluate_game_submission_passed,
)
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.value_objects import (
    AssigneeUserInfo,
    CompletionStatus,
    GameSubmissionDetails,
)
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
    InMemoryHomeworkSubmissionRepository,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from tests.fixtures.async_uow import FakeAsyncUnitOfWork
from tests.fixtures.homework_fixtures import FakeQuizApiClient, make_exercise


def test_evaluate_coding_submission_passed_fail_closed() -> None:
    assert evaluate_coding_submission_passed(None, 9.0) is False
    assert evaluate_coding_submission_passed("PENDING", None) is False
    assert evaluate_coding_submission_passed("PENDING", 10.0) is False
    assert evaluate_coding_submission_passed("GRADED", None) is False
    assert evaluate_coding_submission_passed("GRADED", 6.9) is False
    assert evaluate_coding_submission_passed("GRADED", 7.0) is True
    assert evaluate_coding_submission_passed("COMPLETED", 8.5) is True
    assert evaluate_coding_submission_passed("PASSED", 7.0) is True


def test_evaluate_game_submission_passed_fail_closed() -> None:
    assert (
        evaluate_game_submission_passed(
            is_completed=False,
            answered_count=10,
            total_questions=10,
            is_game_over=False,
            remaining_lives=2,
        )
        is False
    )
    assert (
        evaluate_game_submission_passed(
            is_completed=True,
            answered_count=9,
            total_questions=10,
            is_game_over=False,
            remaining_lives=2,
        )
        is False
    )
    assert (
        evaluate_game_submission_passed(
            is_completed=True,
            answered_count=10,
            total_questions=10,
            is_game_over=True,
            remaining_lives=0,
        )
        is False
    )
    assert (
        evaluate_game_submission_passed(
            is_completed=True,
            answered_count=10,
            total_questions=10,
            is_game_over=False,
            remaining_lives=0,
        )
        is False
    )
    assert (
        evaluate_game_submission_passed(
            is_completed=True,
            answered_count=10,
            total_questions=10,
            is_game_over=False,
            remaining_lives=1,
        )
        is True
    )


def test_evaluate_completion_removes_1_of_1_fallback_when_exercises_empty() -> None:
    sub = HomeworkSubmission.create_coding(
        homework_id=1,
        user_id=10,
        exercise_id="ex-1",
        submitted_at=datetime.now(UTC),
        score=9.0,
        is_passed=True,
    )
    evaluation = evaluate_completion(
        has_coding=True,
        has_game=False,
        submissions=[sub],
        required_exercises=[],
    )
    assert evaluation.completion_status == CompletionStatus.NOT_STARTED
    assert evaluation.total_coding_required == 0
    assert evaluation.total_coding_completed == 0
    assert evaluation.coding_submitted is False


@pytest.mark.asyncio
async def test_webhook_ignores_client_is_passed_and_upgrades_pending_to_graded(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    assert "is_passed" not in HomeworkSubmissionWebhookIn.model_fields

    await in_memory_homework_repo.save(
        HomeworkEntity(id=1, title="Lab 1", slug="lab-1", requires_coding=True)
    )
    handler = RecordHomeworkSubmissionCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        uow=fake_uow,
    )
    t1 = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)

    await handler.execute(
        HomeworkSubmissionWebhookIn(
            lesson_slug="lab-1",
            user_id=5,
            type=SubmissionType.CODING,
            submission_id="sub-100",
            exercise_id="ex-1",
            grading_status="PENDING",
            score=None,
            submitted_at=t1,
        )
    )
    subs = await in_memory_submission_repo.get_submissions_by_user(1, 5)
    assert len(subs) == 1
    assert subs[0].is_passed is False

    await handler.execute(
        HomeworkSubmissionWebhookIn(
            lesson_slug="lab-1",
            user_id=5,
            type=SubmissionType.CODING,
            submission_id="sub-100",
            exercise_id="ex-1",
            grading_status="GRADED",
            score=8.0,
            submitted_at=t1,
        )
    )
    subs_after = await in_memory_submission_repo.get_submissions_by_user(1, 5)
    assert len(subs_after) == 1
    assert subs_after[0].is_passed is True

    # Game over session must be is_passed=False
    await handler.execute(
        HomeworkSubmissionWebhookIn(
            lesson_slug="lab-1",
            user_id=5,
            type=SubmissionType.GAME,
            submission_id="gs-1",
            submitted_at=t1,
            details=GameSubmissionDetails(
                session_id="gs-1",
                is_completed=True,
                answered_count=10,
                total_questions=10,
                is_game_over=True,
                remaining_lives=0,
            ),
        )
    )
    game_subs = [
        s
        for s in await in_memory_submission_repo.get_submissions_by_user(1, 5)
        if s.is_game
    ]
    assert len(game_subs) == 1
    assert game_subs[0].is_passed is False


@pytest.mark.asyncio
async def test_safe_sync_never_overwrites_requires_flags_and_respects_selected_mode(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_quiz_api: FakeQuizApiClient,
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    await in_memory_homework_repo.save(
        HomeworkEntity(
            id=20,
            title="Selected Mode Lab",
            slug="selected-lab",
            selection_mode="SELECTED",
            requires_coding=True,
            requires_game=True,
        )
    )
    await in_memory_exercise_repo.sync_exercises(
        20,
        [
            make_exercise(20, "ex-1", "Ex 1", 1),
            make_exercise(20, "ex-removed", "Removed Ex", 2),
        ],
    )
    # Quiz temporarily reports has_game=False and adds ex-new while removing ex-removed
    fake_quiz_api.set_lesson_metadata(
        "selected-lab",
        {"has_coding": True, "has_game": False, "coding_count": 2, "game_question_count": 0},
    )
    fake_quiz_api.set_lesson_exercises(
        "selected-lab",
        [{"id": "ex-1", "title": "Ex 1 Updated"}, {"id": "ex-new", "title": "Ex New"}],
    )

    sync_handler = SyncHomeworkFromQuizCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        exercise_repo=in_memory_exercise_repo,
        quiz_api=cast(QuizApiClient, fake_quiz_api),
        uow=fake_uow,
    )
    await sync_handler.execute(20)

    hw_after = await in_memory_homework_repo.get_by_id(20)
    assert hw_after is not None
    assert hw_after.requires_coding is True
    assert hw_after.requires_game is True  # NEVER overwritten!

    active = await in_memory_exercise_repo.get_active_by_homework(20)
    # ex-removed soft-deleted; ex-new NOT auto-added in SELECTED mode
    assert [e.exercise_id for e in active] == ["ex-1"]


@pytest.mark.asyncio
async def test_check_overdue_runs_pre_overdue_reconcile_before_flagging(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_quiz_api: FakeQuizApiClient,
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    dl = datetime(2026, 12, 18, 23, 59, 59, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
    await in_memory_homework_repo.save(
        HomeworkEntity(
            id=30,
            title="Reconcile Lab",
            slug="reconcile-lab",
            deadline=dl,
            requires_coding=True,
            requires_game=False,
        )
    )
    await in_memory_exercise_repo.sync_exercises(
        30, [make_exercise(30, "ex-1", "Ex 1", 1)]
    )
    in_memory_assignee_repo.set_homework_info(
        30, "Reconcile Lab", True, False, "reconcile-lab"
    )
    in_memory_assignee_repo.set_assignees(
        30,
        [AssigneeUserInfo(user_id=77, name="Student 77", avatar_url=None, deadline=dl)],
        default_deadline=dl,
    )
    # Webhook was dropped, but Quiz has a passing on-time submission!
    fake_quiz_api.set_lesson_exercises("reconcile-lab", [{"id": "ex-1", "title": "Ex 1"}])
    fake_quiz_api.set_coding_submissions(
        "reconcile-lab",
        [
            {
                "submission_id": "sub-77",
                "user_id": 77,
                "exercise_id": "ex-1",
                "grading_status": "GRADED",
                "score": 8.5,
                "submitted_at": "2026-12-18T10:00:00Z",
            }
        ],
    )

    sync_handler = SyncHomeworkFromQuizCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        exercise_repo=in_memory_exercise_repo,
        quiz_api=cast(QuizApiClient, fake_quiz_api),
        uow=fake_uow,
    )
    overdue_handler = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=fake_uow,
        sync_homework=sync_handler,
    )

    overdue_count = await overdue_handler.execute(target_date=date(2026, 12, 18))
    assert overdue_count == 0
