"""
Unit tests for the Max Deadline Rule (Bảo lưu quyền lợi tối đa).

Only the in-memory handler-level test stays here. The database-level tests that
drove the AsyncSession repositories (``HomeworkRepository`` /
``HomeworkAssigneeRepository``) were migrated to
``tests/integration/homework/test_homework_deadlines_unit_migration_max_deadline_rule.py``
because those repositories are now fully async.
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from app.homework.application.commands import UpdateHomeworkCommandHandler
from app.homework.application.dtos import HomeworkUpdate
from app.homework.domain.entity import Homework
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from tests.fixtures.async_uow import FakeAsyncUnitOfWork


@pytest.mark.asyncio
async def test_update_homework_use_case_protects_individual_deadlines(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_uow: FakeAsyncUnitOfWork,
):
    """
    Test Case 4: Kiểm tra UpdateHomeworkCommandHandler chuyển đúng force_override flag
    cho AssigneeRepository và bảo lưu hạn cá nhân đúng theo luật Max Deadline.
    """
    fake_quiz_api = AsyncMock(spec=QuizApiClient)
    fake_quiz_api.get_lesson_metadata = AsyncMock(
        return_value={"slug": "python-01", "has_coding": True, "has_game": False}
    )
    fake_quiz_api.get_lesson_exercises = AsyncMock(return_value=[])

    existing_hw = Homework(
        id=10,
        title="Python Bài 1",
        slug="python-01",
        requires_coding=True,
        requires_game=False,
    )
    await in_memory_homework_repo.add(existing_hw)

    # User 1 có hạn hoãn 15/11, User 2 có hạn gốc 10/11
    user_1_deadline = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
    user_2_deadline = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
    await in_memory_assignee_repo.assign_users(10, [1], user_1_deadline)
    await in_memory_assignee_repo.assign_users(10, [2], user_2_deadline)

    use_case = UpdateHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        quiz_api=fake_quiz_api,  # type: ignore[arg-type]
        uow=fake_uow,
    )

    # 1. Update bình thường (force_override_deadlines=False) với hạn mới 12/11
    new_dl = datetime(2026, 11, 12, 12, 0, tzinfo=UTC)
    await use_case.execute(
        homework_id=10,
        data=HomeworkUpdate(
            deadline=new_dl,
            force_override_deadlines=False,
        ),
    )

    # Học sinh 1 (hạn hoãn 15/11 > 12/11) được bảo lưu quyền lợi
    assert await in_memory_assignee_repo.get_user_deadline(10, 1) == user_1_deadline
    # Học sinh 2 (hạn cũ 10/11 < 12/11) được nâng lên 12/11
    assert await in_memory_assignee_repo.get_user_deadline(10, 2) == new_dl

    # 2. Update với force_override_deadlines=True với hạn ép rút ngắn 09/11
    earlier_dl = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)
    await use_case.execute(
        homework_id=10,
        data=HomeworkUpdate(
            deadline=earlier_dl,
            force_override_deadlines=True,
        ),
    )

    # Cả 2 học sinh bị ghi đè hoàn toàn về 09/11
    assert await in_memory_assignee_repo.get_user_deadline(10, 1) == earlier_dl
    assert await in_memory_assignee_repo.get_user_deadline(10, 2) == earlier_dl
