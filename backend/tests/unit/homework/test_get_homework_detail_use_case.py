"""Unit tests for GetHomeworkDetailQueryHandler (official active exercise catalog)."""

import pytest

from app.homework.application.queries import GetHomeworkDetailQueryHandler
from app.homework.domain.entity import Homework
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
)
from tests.fixtures.homework_fixtures import make_exercise


@pytest.mark.asyncio
async def test_get_homework_detail_returns_official_active_exercises_from_repo(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
):
    """GetHomeworkDetailQueryHandler đọc danh mục bài con chính thức từ HomeworkExerciseRepositoryPort (chỉ active)."""
    await in_memory_homework_repo.save(
        Homework(
            id=79,
            title="Gen2: Đại số tuyến tính",
            slug="dai-so-tuyen-tinh",
            requires_coding=True,
            requires_game=True,
        )
    )
    in_memory_exercise_repo.add(
        make_exercise(79, "ex-2", title="Bài tập 2", order_index=2, is_active=True)
    )
    in_memory_exercise_repo.add(
        make_exercise(79, "ex-1", title="Bài tập 1", order_index=1, is_active=True)
    )
    in_memory_exercise_repo.add(
        make_exercise(
            79, "ex-old", title="Bài cũ đã gỡ", order_index=3, is_active=False
        )
    )

    handler = GetHomeworkDetailQueryHandler(
        homework_repo=in_memory_homework_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
    )

    result = await handler.execute(79)

    assert result is not None
    assert result.id == 79
    assert len(result.coding_exercises) == 2
    assert [e.exercise_id for e in result.coding_exercises] == ["ex-1", "ex-2"]
    assert result.coding_exercises[0].title == "Bài tập 1"
    assert result.coding_exercises[1].title == "Bài tập 2"
