"""Unit tests for US1: selective coding exercises, fail-fast creation, and dual deadlines."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast

import pytest

from app.homework.application.commands import (
    CreateHomeworkCommandHandler,
    UpdateHomeworkCommandHandler,
)
from app.homework.application.dtos import HomeworkCreate, HomeworkUpdate
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.domain.exceptions import ValidationDomainError
from tests.fixtures.async_uow import FakeAsyncUnitOfWork
from tests.fixtures.homework_fixtures import FakeQuizApiClient


@pytest.mark.asyncio
async def test_create_homework_selective_exercises_and_common_deadline(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_quiz_api: FakeQuizApiClient,
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    fake_quiz_api.set_lesson_metadata(
        "ml-week-1",
        {
            "slug": "ml-week-1",
            "name": "ML Week 1",
            "has_coding": True,
            "has_game": True,
            "coding_count": 5,
            "game_question_count": 10,
            "is_ready": True,
        },
    )
    fake_quiz_api.set_lesson_exercises(
        "ml-week-1",
        [{"id": f"ex-{i}", "title": f"Ex {i}", "order_index": i} for i in range(1, 6)],
    )

    handler = CreateHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        quiz_api=cast(QuizApiClient, fake_quiz_api),
        uow=fake_uow,
    )
    common_dl = datetime(2026, 12, 25, 16, 59, 0, tzinfo=UTC)
    created = await handler.execute(
        HomeworkCreate(
            title="Tuần 1: Linear Regression",
            slug="ml-week-1",
            deadline=common_dl,
            requires_coding=True,
            requires_game=True,
            selection_mode="SELECTED",
            selected_exercise_ids=["ex-1", "ex-3", "ex-5"],
            assignee_ids=[1, 2],
        )
    )

    assert created.deadline == common_dl
    assert created.selection_mode == "SELECTED"
    active = await in_memory_exercise_repo.get_active_by_homework(created.id)
    assert [e.exercise_id for e in active] == ["ex-1", "ex-3", "ex-5"]
    assert await in_memory_assignee_repo.get_user_deadline(created.id, 1) == common_dl
    assert await in_memory_assignee_repo.get_user_deadline(created.id, 2) == common_dl


@pytest.mark.asyncio
async def test_create_homework_fail_fast_when_selected_exercises_empty(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_quiz_api: FakeQuizApiClient,
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    fake_quiz_api.set_lesson_metadata(
        "ml-week-1",
        {"slug": "ml-week-1", "name": "ML Week 1", "has_coding": True, "has_game": False},
    )
    fake_quiz_api.set_lesson_exercises("ml-week-1", [{"id": "ex-1", "title": "Ex 1"}])

    handler = CreateHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        quiz_api=cast(QuizApiClient, fake_quiz_api),
        uow=fake_uow,
    )
    with pytest.raises(ValidationDomainError, match="ít nhất một bài tập con"):
        await handler.execute(
            HomeworkCreate(
                title="Fail Fast Empty",
                slug="ml-week-1",
                deadline=datetime.now(UTC) + timedelta(days=3),
                requires_coding=True,
                requires_game=False,
                selection_mode="SELECTED",
                selected_exercise_ids=[],
            )
        )
    assert await in_memory_homework_repo.get_all() == []


@pytest.mark.asyncio
async def test_update_homework_preserves_extended_personal_deadline(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_quiz_api: FakeQuizApiClient,
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    fake_quiz_api.set_lesson_metadata(
        "ml-week-1",
        {"slug": "ml-week-1", "name": "ML Week 1", "has_coding": True, "has_game": False},
    )
    fake_quiz_api.set_lesson_exercises(
        "ml-week-1",
        [{"id": "ex-1", "title": "Ex 1"}, {"id": "ex-2", "title": "Ex 2"}],
    )
    create_handler = CreateHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        quiz_api=cast(QuizApiClient, fake_quiz_api),
        uow=fake_uow,
    )
    initial_dl = datetime(2026, 12, 20, 16, 59, 0, tzinfo=UTC)
    created = await create_handler.execute(
        HomeworkCreate(
            title="Dual Deadline Test",
            slug="ml-week-1",
            deadline=initial_dl,
            requires_coding=True,
            requires_game=False,
            selected_exercise_ids=["ex-1", "ex-2"],
            assignee_ids=[1, 2],
        )
    )

    # Extend student 2 by 5 days
    extended_dl = initial_dl + timedelta(days=5)
    await in_memory_assignee_repo.update_deadline(created.id, 2, extended_dl)

    # Admin updates common deadline by +2 days without force_override
    new_common_dl = initial_dl + timedelta(days=2)
    update_handler = UpdateHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        quiz_api=cast(QuizApiClient, fake_quiz_api),
        uow=fake_uow,
    )
    updated = await update_handler.execute(
        created.id,
        HomeworkUpdate(
            deadline=new_common_dl,
            selected_exercise_ids=["ex-1"],
            force_override_deadlines=False,
        ),
    )

    assert updated.deadline == new_common_dl
    assert await in_memory_assignee_repo.get_user_deadline(created.id, 1) == new_common_dl
    assert await in_memory_assignee_repo.get_user_deadline(created.id, 2) == extended_dl
    active = await in_memory_exercise_repo.get_active_by_homework(created.id)
    assert [e.exercise_id for e in active] == ["ex-1"]
