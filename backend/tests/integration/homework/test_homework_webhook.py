"""PostgreSQL integration tests for homework submission webhook ingestion and audit queries."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from worker_app.container import build_container

from app.homework.application.commands import (
    RecordHomeworkSubmissionCommandHandler,
)
from app.homework.application.dtos import (
    HomeworkSubmissionWebhookIn,
    HomeworkWebhookResponse,
)
from app.homework.application.queries import (
    GetUserHomeworkSubmissionsQueryHandler,
)
from app.homework.domain.entity import SubmissionType
from app.homework.infrastructure.model import (
    HomeworkModel,
    HomeworkSubmissionModel,
)
from tests.integration.helpers import seed_user


def test_webhook_ignores_external_user_and_unknown_slug(
    isolated_database, sync_session_factory
) -> None:
    """User ngoài nền tảng (id >= 1_000_000) và slug không tồn tại đều bị bỏ qua."""
    internal_user = seed_user(sync_session_factory, name="Internal Student")
    now = datetime.now(UTC)

    async def _run() -> tuple[HomeworkWebhookResponse, HomeworkWebhookResponse]:
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(RecordHomeworkSubmissionCommandHandler)
                ext_res = await handler.execute(
                    HomeworkSubmissionWebhookIn(
                        lesson_slug="batch-normalization",
                        user_id=1_000_005,
                        type=SubmissionType.CODING,
                        submitted_at=now,
                    )
                )
            async with container() as scope:
                handler = await scope.get(RecordHomeworkSubmissionCommandHandler)
                missing_res = await handler.execute(
                    HomeworkSubmissionWebhookIn(
                        lesson_slug="nonexistent-slug",
                        user_id=internal_user,
                        type=SubmissionType.CODING,
                        submitted_at=now,
                    )
                )
            return ext_res, missing_res
        finally:
            await container.close()

    ext_res, missing_res = asyncio.run(_run())

    assert ext_res.status == "ignored"
    assert ext_res.reason is not None and "External user" in ext_res.reason
    assert missing_res.status == "ignored"
    assert missing_res.reason is not None and "Homework not found" in missing_res.reason

    with sync_session_factory() as session:
        rows = session.scalars(select(HomeworkSubmissionModel)).all()
    assert rows == []


def test_webhook_records_coding_and_game_submissions_and_queries_audit_trail(
    isolated_database, sync_session_factory
) -> None:
    """Ghi nhận bài nộp coding + game kèm chi tiết và truy vấn lại đầy đủ qua GetUserHomeworkSubmissionsQueryHandler."""
    student_id = seed_user(sync_session_factory, name="Webhook Student")
    with sync_session_factory() as session:
        homework = HomeworkModel(
            title="Deep Learning Lab",
            slug="dl-lab",
            link="https://quiz.example/homeworks/dl-lab",
            requires_coding=True,
            requires_game=True,
        )
        session.add(homework)
        session.commit()
        homework_id = int(homework.id)

    t1 = datetime(2026, 11, 10, 10, 0, tzinfo=UTC)
    t2 = t1 + timedelta(minutes=20)

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(RecordHomeworkSubmissionCommandHandler)
                coding_res = await handler.execute(
                    HomeworkSubmissionWebhookIn(
                        lesson_slug="dl-lab",
                        user_id=student_id,
                        type=SubmissionType.CODING,
                        submitted_at=t1,
                        exercise_id="uuid-ex-1",
                        exercise_title="Bài tập 1: Cài đặt CNN",
                        submission_id="sub-uuid-1",
                        attempt_number=1,
                        score=95.0,
                        original_filename="cnn.py",
                        is_passed=True,
                    )
                )
            async with container() as scope:
                handler = await scope.get(RecordHomeworkSubmissionCommandHandler)
                game_res = await handler.execute(
                    HomeworkSubmissionWebhookIn(
                        lesson_slug="dl-lab",
                        user_id=student_id,
                        type=SubmissionType.GAME,
                        submitted_at=t2,
                        submission_id="sess-uuid-1",
                        score=100.0,
                        is_passed=True,
                        details={"final_score": 100.0},
                    )
                )
            async with container() as scope:
                query = await scope.get(GetUserHomeworkSubmissionsQueryHandler)
                history = await query.execute(
                    homework_id=homework_id, user_id=student_id
                )
            return coding_res, game_res, history
        finally:
            await container.close()

    coding_res, game_res, history = asyncio.run(_run())

    assert coding_res.status == "recorded"
    assert coding_res.homework_id == homework_id
    assert coding_res.submission_id is not None
    assert coding_res.exercise_id == "uuid-ex-1"

    assert game_res.status == "recorded"
    assert game_res.homework_id == homework_id
    assert game_res.submission_id is not None

    assert len(history) == 2
    by_type = {item.submission_type: item for item in history}
    assert by_type[SubmissionType.CODING].exercise_id == "uuid-ex-1"
    assert by_type[SubmissionType.CODING].exercise_title == "Bài tập 1: Cài đặt CNN"
    assert by_type[SubmissionType.CODING].score == 95.0
    assert by_type[SubmissionType.GAME].score == 100.0


def test_webhook_append_only_preserves_earlier_submission_and_deduplicates_replay(
    isolated_database, sync_session_factory
) -> None:
    """Nộp lần 1 (sub-1) rồi nộp lại (sub-2) cùng exercise_id lưu 2 bản ghi riêng biệt; gửi lặp sub-2 là idempotent update."""
    student_id = seed_user(sync_session_factory, name="Append-Only Student")
    with sync_session_factory() as session:
        homework = HomeworkModel(
            title="Append-Only Lab",
            slug="append-only-lab",
            link="https://quiz.example/homeworks/append-only-lab",
            requires_coding=True,
            requires_game=False,
        )
        session.add(homework)
        session.commit()
        homework_id = int(homework.id)

    t1 = datetime(2026, 11, 10, 10, 0, tzinfo=UTC)
    t2 = t1 + timedelta(days=2)

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(RecordHomeworkSubmissionCommandHandler)
                r1 = await handler.execute(
                    HomeworkSubmissionWebhookIn(
                        lesson_slug="append-only-lab",
                        user_id=student_id,
                        type=SubmissionType.CODING,
                        submitted_at=t1,
                        exercise_id="uuid-ex-1",
                        submission_id="sub-1",
                        attempt_number=1,
                        score=90.0,
                        is_passed=True,
                    )
                )
            async with container() as scope:
                handler = await scope.get(RecordHomeworkSubmissionCommandHandler)
                r2 = await handler.execute(
                    HomeworkSubmissionWebhookIn(
                        lesson_slug="append-only-lab",
                        user_id=student_id,
                        type=SubmissionType.CODING,
                        submitted_at=t2,
                        exercise_id="uuid-ex-1",
                        submission_id="sub-2",
                        attempt_number=2,
                        score=100.0,
                        is_passed=True,
                    )
                )
            async with container() as scope:
                handler = await scope.get(RecordHomeworkSubmissionCommandHandler)
                r2_dup = await handler.execute(
                    HomeworkSubmissionWebhookIn(
                        lesson_slug="append-only-lab",
                        user_id=student_id,
                        type=SubmissionType.CODING,
                        submitted_at=t2,
                        exercise_id="uuid-ex-1",
                        submission_id="sub-2",
                        attempt_number=2,
                        score=100.0,
                        is_passed=True,
                    )
                )
            return r1, r2, r2_dup
        finally:
            await container.close()

    r1, r2, r2_dup = asyncio.run(_run())

    assert r1.status == "recorded"
    assert r2.status == "recorded"
    assert r2_dup.status == "updated"
    assert r1.submission_id != r2.submission_id
    assert r2_dup.submission_id == r2.submission_id

    with sync_session_factory() as session:
        rows = session.scalars(
            select(HomeworkSubmissionModel).where(
                HomeworkSubmissionModel.homework_id == homework_id,
                HomeworkSubmissionModel.user_id == student_id,
            )
        ).all()
    assert len(rows) == 2
    assert {row.submitted_at.astimezone(UTC) for row in rows} == {t1, t2}
