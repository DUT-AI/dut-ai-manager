"""US2: homework SSOT completion and per-assignee deadline port."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from worker_app.container import build_container

from app.core.principal import AuthPrincipal, PrincipalType
from app.homework.application.commands import (
    RecordHomeworkSubmissionCommandHandler,
)
from app.homework.application.dtos import HomeworkSubmissionWebhookIn
from app.homework.contracts import HomeworkDeadlinePort
from app.homework.domain.entity import SubmissionType
from app.homework.domain.ports import (
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.value_objects import CompletionStatus
from app.homework.infrastructure.model import (
    HomeworkAssigneeModel,
    HomeworkModel,
)
from app.shared.infrastructure.outbox_model import OutboxEventModel
from tests.integration.helpers import seed_user


def _admin_actor() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=999,
        actor_type=PrincipalType.USER,
        name="Homework Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def test_deadline_port_affects_only_target_assignee(
    isolated_database, sync_session_factory
) -> None:
    first_assignee = seed_user(sync_session_factory, name="Assignee One")
    second_assignee = seed_user(sync_session_factory, name="Assignee Two")
    base_deadline = datetime(2026, 1, 10, 12, 0, tzinfo=UTC)
    with sync_session_factory() as session:
        homework = HomeworkModel(
            title="Deadline Homework",
            slug="deadline-homework",
            link="https://quiz.example/homeworks/deadline-homework",
            requires_coding=True,
            requires_game=False,
        )
        session.add(homework)
        session.flush()
        homework_id = int(homework.id)
        session.add(
            HomeworkAssigneeModel(
                homework_id=homework_id,
                user_id=first_assignee,
                deadline=base_deadline,
            )
        )
        session.add(
            HomeworkAssigneeModel(
                homework_id=homework_id,
                user_id=second_assignee,
                deadline=base_deadline,
            )
        )
        session.commit()

    extended_deadline = base_deadline + timedelta(days=2)
    second_extended = base_deadline + timedelta(days=4)

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                port = await scope.get(HomeworkDeadlinePort)
                actor = _admin_actor()
                returned = await port.extend_assignee_deadline(
                    homework_id,
                    first_assignee,
                    extended_deadline,
                    actor,
                )
                assert returned == extended_deadline

            with sync_session_factory() as session:
                deadlines = {
                    row.user_id: row.deadline
                    for row in session.scalars(
                        select(HomeworkAssigneeModel).where(
                            HomeworkAssigneeModel.homework_id == homework_id
                        )
                    ).all()
                }
            assert deadlines[first_assignee].astimezone(UTC) == extended_deadline
            assert deadlines[second_assignee].astimezone(UTC) == base_deadline

            async with container() as scope:
                port = await scope.get(HomeworkDeadlinePort)
                actor = _admin_actor()
                await port.restore_assignee_deadline(
                    homework_id,
                    first_assignee,
                    base_deadline,
                    actor,
                )
                await port.extend_assignee_deadline(
                    homework_id,
                    second_assignee,
                    second_extended,
                    actor,
                )

            with sync_session_factory() as session:
                deadlines = {
                    row.user_id: row.deadline
                    for row in session.scalars(
                        select(HomeworkAssigneeModel).where(
                            HomeworkAssigneeModel.homework_id == homework_id
                        )
                    ).all()
                }
            return deadlines
        finally:
            await container.close()

    deadlines = asyncio.run(_run())
    assert deadlines[first_assignee].astimezone(UTC) == base_deadline
    assert deadlines[second_assignee].astimezone(UTC) == second_extended


def test_submission_records_ssot_evaluation_and_graded_event(
    isolated_database, sync_session_factory
) -> None:
    assignee = seed_user(sync_session_factory, name="SSOT Assignee")
    with sync_session_factory() as session:
        homework = HomeworkModel(
            title="SSOT Homework",
            slug="ssot-homework",
            link="https://quiz.example/homeworks/ssot-homework",
            requires_coding=True,
            requires_game=False,
        )
        session.add(homework)
        session.commit()
        homework_id = int(homework.id)

    submitted_at = datetime.now(UTC)
    payload = HomeworkSubmissionWebhookIn(
        lesson_slug="ssot-homework",
        user_id=assignee,
        type=SubmissionType.CODING,
        submitted_at=submitted_at,
        is_passed=True,
        exercise_id="ex-001",
        exercise_title="Exercise One",
        submission_id="sub-001",
        attempt_number=1,
        score=9.5,
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(
                    RecordHomeworkSubmissionCommandHandler
                )
                result = await handler.execute(payload)

            async with container() as scope:
                homework_repo = await scope.get(HomeworkRepositoryPort)
                submission_repo = await scope.get(
                    HomeworkSubmissionRepositoryPort
                )
                homework_entity = await homework_repo.get_by_id(homework_id)
                submissions = (
                    await submission_repo.get_submissions_by_homework(
                        homework_id
                    )
                )
                assert homework_entity is not None
                evaluation = homework_entity.evaluate_submissions(
                    submissions,
                    required_exercises=[],
                    deadline=submitted_at + timedelta(hours=1),
                    reference_time=submitted_at,
                )
            return result, evaluation
        finally:
            await container.close()

    result, evaluation = asyncio.run(_run())

    assert result.status == "recorded"
    assert result.homework_id == homework_id
    assert result.submission_id is not None
    assert result.user_id == assignee
    assert evaluation.completion_status == CompletionStatus.COMPLETED
    assert evaluation.is_submitted is True
    assert evaluation.is_completed_on_time is True
    assert evaluation.coding_is_late is False

    with sync_session_factory() as session:
        count = session.scalar(
            select(func.count())
            .select_from(OutboxEventModel)
            .where(
                OutboxEventModel.event_type == "homework.graded.v1",
                OutboxEventModel.aggregate_type == "homework",
                OutboxEventModel.aggregate_id == str(homework_id),
            )
        )
        event = session.scalars(
            select(OutboxEventModel)
            .where(OutboxEventModel.event_type == "homework.graded.v1")
            .order_by(OutboxEventModel.created_at.asc())
        ).first()
    assert count == 1
    assert event is not None
    assert event.payload["homework_id"] == homework_id
    assert event.payload["user_id"] == assignee
    assert event.payload["score"] == 9.5
