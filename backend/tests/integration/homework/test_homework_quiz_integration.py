"""PostgreSQL integration tests for homework overdue checks and Quiz API sync."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from worker_app.container import build_container

from app.homework.application.commands import (
    CheckOverdueHomeworkCommandHandler,
    SyncHomeworkFromQuizCommandHandler,
)
from app.homework.application.dtos import SyncHomeworkResult
from app.homework.domain.entity import SubmissionType
from app.homework.infrastructure.model import (
    HomeworkAssigneeModel,
    HomeworkExerciseModel,
    HomeworkModel,
    HomeworkSubmissionModel,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.infrastructure.outbox_model import OutboxEventModel
from tests.integration.helpers import seed_user


def test_overdue_check_emits_outbox_events_for_incomplete_assignees(
    isolated_database, sync_session_factory
) -> None:
    """Thiếu cả Coding & Game, thiếu Coding hoặc thiếu Game đều phát đúng 1 outbox event; xong đủ đúng hạn thì không phát."""
    missing_both = seed_user(sync_session_factory, name="Missing Both")
    missing_coding = seed_user(sync_session_factory, name="Missing Coding")
    missing_game = seed_user(sync_session_factory, name="Missing Game")
    completed_both = seed_user(sync_session_factory, name="Completed Both")

    deadline = datetime(2026, 10, 10, 10, 0, tzinfo=UTC)
    before_deadline = deadline - timedelta(minutes=15)

    with sync_session_factory() as session:
        homework = HomeworkModel(
            title="Lesson 1: Python Basics & Game Quiz",
            slug="lesson-1-python-basics",
            link="https://quiz.example/homeworks/lesson-1-python-basics",
            requires_coding=True,
            requires_game=True,
        )
        session.add(homework)
        session.flush()
        homework_id = int(homework.id)

        for uid in (missing_both, missing_coding, missing_game, completed_both):
            session.add(
                HomeworkAssigneeModel(
                    homework_id=homework_id,
                    user_id=uid,
                    deadline=deadline,
                )
            )

        session.add_all(
            [
                # missing_coding: finished game only
                HomeworkSubmissionModel(
                    homework_id=homework_id,
                    user_id=missing_coding,
                    submission_type=SubmissionType.GAME.value,
                    submitted_at=before_deadline,
                    is_passed=True,
                ),
                # missing_game: finished coding only
                HomeworkSubmissionModel(
                    homework_id=homework_id,
                    user_id=missing_game,
                    submission_type=SubmissionType.CODING.value,
                    exercise_id="default",
                    submitted_at=before_deadline,
                    is_passed=True,
                ),
                # completed_both: finished both coding and game on time
                HomeworkSubmissionModel(
                    homework_id=homework_id,
                    user_id=completed_both,
                    submission_type=SubmissionType.CODING.value,
                    exercise_id="default",
                    submitted_at=before_deadline,
                    is_passed=True,
                ),
                HomeworkSubmissionModel(
                    homework_id=homework_id,
                    user_id=completed_both,
                    submission_type=SubmissionType.GAME.value,
                    submitted_at=before_deadline,
                    is_passed=True,
                ),
            ]
        )
        session.commit()

    async def _run() -> int:
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(CheckOverdueHomeworkCommandHandler)
                return await handler.execute(target_date=deadline.date())
        finally:
            await container.close()

    asyncio.run(_run())

    with sync_session_factory() as session:
        events = session.scalars(
            select(OutboxEventModel).where(
                OutboxEventModel.event_type == "homework.overdue_detected.v1",
                OutboxEventModel.aggregate_type == "homework",
                OutboxEventModel.aggregate_id == str(homework_id),
            )
        ).all()

    overdue_user_ids = [int(event.payload["user_id"]) for event in events]
    assert len(overdue_user_ids) == 3
    assert set(overdue_user_ids) == {missing_both, missing_coding, missing_game}
    assert completed_both not in overdue_user_ids


def test_overdue_check_ignores_unassigned_homework(
    isolated_database, sync_session_factory
) -> None:
    """Bài tập chưa gán assignee nào sẽ không phát sự kiện vi phạm."""
    with sync_session_factory() as session:
        session.add(
            HomeworkModel(
                title="Unassigned Homework",
                slug="unassigned-homework",
                link="https://quiz.example/homeworks/unassigned-homework",
                requires_coding=True,
                requires_game=False,
            )
        )
        session.commit()

    async def _run() -> int:
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(CheckOverdueHomeworkCommandHandler)
                return await handler.execute(
                    target_date=datetime(2026, 10, 12, tzinfo=UTC).date()
                )
        finally:
            await container.close()

    processed = asyncio.run(_run())
    assert processed == 0

    with sync_session_factory() as session:
        events = session.scalars(select(OutboxEventModel)).all()
    assert events == []


def test_sync_homework_refreshes_metadata_exercises_and_submissions(
    isolated_database,
    sync_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Đồng bộ từ Quiz API cập nhật cờ coding/game, danh mục bài con, parse ISO timestamp, tôn trọng FAILED và bỏ qua external user."""
    student_id = seed_user(sync_session_factory, name="Quiz Student")
    with sync_session_factory() as session:
        homework = HomeworkModel(
            title="Machine Learning 101",
            slug="ml-101",
            link="https://quiz.example/homeworks/ml-101",
            requires_coding=False,
            requires_game=False,
        )
        session.add(homework)
        session.commit()
        homework_id = int(homework.id)

    monkeypatch.setattr(
        QuizApiClient,
        "get_lesson_metadata",
        AsyncMock(
            return_value={
                "slug": "ml-101",
                "name": "Machine Learning 101",
                "has_coding": True,
                "has_game": True,
                "coding_count": 2,
                "game_question_count": 10,
            }
        ),
    )
    monkeypatch.setattr(
        QuizApiClient,
        "get_lesson_exercises",
        AsyncMock(
            return_value=[
                {"id": "ex-1", "title": "Linear Regression"},
                {"id": "ex-2", "title": "Logistic Regression"},
            ]
        ),
    )
    monkeypatch.setattr(
        QuizApiClient,
        "get_homework_submissions_for_sync",
        AsyncMock(
            return_value=[
                {
                    "submission_id": "sub-c1",
                    "user_id": student_id,
                    "exercise_id": "ex-1",
                    "exercise_title": "Linear Regression",
                    "score": 100,
                    "status": "PASSED",
                    "attempt_number": 1,
                    "submitted_at": "2026-11-01T08:00:00Z",
                },
                {
                    "submission_id": "sub-c2",
                    "user_id": student_id,
                    "exercise_id": "ex-2",
                    "exercise_title": "Logistic Regression",
                    "score": 0,
                    "status": "FAILED",
                    "attempt_number": 1,
                    "submitted_at": "2026-11-01T08:15:00Z",
                },
                {
                    "submission_id": "sub-ext",
                    "user_id": 1_000_005,
                    "exercise_id": "ex-1",
                    "score": 100,
                    "status": "PASSED",
                    "submitted_at": "2026-11-01T08:20:00Z",
                },
            ]
        ),
    )
    monkeypatch.setattr(
        QuizApiClient,
        "get_game_sessions_for_sync",
        AsyncMock(
            return_value=[
                {
                    "session_id": "sess-g1",
                    "user_id": student_id,
                    "is_completed": True,
                    "completed_at": "2026-11-01T08:30:00.000Z",
                    "final_score": 150,
                }
            ]
        ),
    )

    async def _run() -> SyncHomeworkResult:
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(SyncHomeworkFromQuizCommandHandler)
                return await handler.execute(homework_id=homework_id)
        finally:
            await container.close()

    result = asyncio.run(_run())

    assert isinstance(result, SyncHomeworkResult)
    assert result.requires_coding is True
    assert result.requires_game is True
    assert result.coding_exercises_count == 2
    assert result.game_questions_count == 10
    assert result.synced_coding_count == 2
    assert result.synced_game_count == 1
    assert result.last_synced_at is not None

    with sync_session_factory() as session:
        hw_row = session.get(HomeworkModel, homework_id)
        assert hw_row is not None
        assert hw_row.requires_coding is True
        assert hw_row.requires_game is True
        assert hw_row.last_synced_at is not None

        exercises = session.scalars(
            select(HomeworkExerciseModel)
            .where(
                HomeworkExerciseModel.homework_id == homework_id,
                HomeworkExerciseModel.is_active.is_(True),
            )
            .order_by(HomeworkExerciseModel.order_index.asc())
        ).all()
        assert [ex.exercise_id for ex in exercises] == ["ex-1", "ex-2"]

        submissions = session.scalars(
            select(HomeworkSubmissionModel).where(
                HomeworkSubmissionModel.homework_id == homework_id
            )
        ).all()
        by_ext_id = {sub.external_submission_id: sub for sub in submissions}
        assert set(by_ext_id) == {"sub-c1", "sub-c2", "sess-g1"}
        assert by_ext_id["sub-c1"].is_passed is True
        assert by_ext_id["sub-c2"].is_passed is False
        assert by_ext_id["sess-g1"].is_passed is True


def test_sync_homework_metadata_failsafe_on_network_error(
    isolated_database,
    sync_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Khi Quiz API lỗi mạng ở metadata/exercises, giữ nguyên danh mục cũ và vẫn đồng bộ submissions."""
    student_id = seed_user(sync_session_factory, name="Failsafe Student")
    with sync_session_factory() as session:
        homework = HomeworkModel(
            title="Deep Learning",
            slug="deep-learning",
            link="https://quiz.example/homeworks/deep-learning",
            requires_coding=True,
            requires_game=False,
        )
        session.add(homework)
        session.flush()
        homework_id = int(homework.id)
        session.add(
            HomeworkExerciseModel(
                homework_id=homework_id,
                exercise_id="ex-dl-1",
                title="Backpropagation",
                order_index=1,
                is_active=True,
            )
        )
        session.commit()

    monkeypatch.setattr(
        QuizApiClient,
        "get_lesson_metadata",
        AsyncMock(side_effect=RuntimeError("metadata network error")),
    )
    monkeypatch.setattr(
        QuizApiClient,
        "get_lesson_exercises",
        AsyncMock(side_effect=RuntimeError("exercises network error")),
    )
    monkeypatch.setattr(
        QuizApiClient,
        "get_homework_submissions_for_sync",
        AsyncMock(
            return_value=[
                {
                    "submission_id": "sub-dl-1",
                    "user_id": student_id,
                    "exercise_id": "ex-dl-1",
                    "exercise_title": "Backpropagation",
                    "score": 95,
                    "attempt_number": 1,
                    "submitted_at": "2026-11-01T09:00:00Z",
                }
            ]
        ),
    )

    async def _run() -> SyncHomeworkResult:
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(SyncHomeworkFromQuizCommandHandler)
                return await handler.execute(homework_id=homework_id)
        finally:
            await container.close()

    result = asyncio.run(_run())

    assert result.requires_coding is True
    assert result.requires_game is False
    assert result.coding_exercises_count == 1
    assert result.synced_coding_count == 1

    with sync_session_factory() as session:
        exercises = session.scalars(
            select(HomeworkExerciseModel).where(
                HomeworkExerciseModel.homework_id == homework_id,
                HomeworkExerciseModel.is_active.is_(True),
            )
        ).all()
        submissions = session.scalars(
            select(HomeworkSubmissionModel).where(
                HomeworkSubmissionModel.homework_id == homework_id
            )
        ).all()
    assert [ex.exercise_id for ex in exercises] == ["ex-dl-1"]
    assert len(submissions) == 1
    assert submissions[0].external_submission_id == "sub-dl-1"
