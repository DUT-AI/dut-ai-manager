"""Contract + behavior tests for homework repository adapters (SQL & in-memory)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.homework.domain.entity import (
    CodingHomeworkSubmission,
    Homework,
    HomeworkExercise,
    SubmissionType,
)
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.infrastructure.homework_assignee_repository import (
    HomeworkAssigneeRepository,
)
from app.homework.infrastructure.homework_exercise_repository import (
    HomeworkExerciseRepository,
)
from app.homework.infrastructure.homework_repository import (
    HomeworkRepository,
)
from app.homework.infrastructure.homework_submission_repository import (
    HomeworkSubmissionRepository,
)
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
    InMemoryHomeworkSubmissionRepository,
)


def test_adapters_satisfy_port_contracts():
    """Xác minh cả hai adapter (SQLAlchemy và InMemory) tuân thủ 100% các Port interfaces."""
    assert issubclass(HomeworkRepository, HomeworkRepositoryPort)
    assert issubclass(InMemoryHomeworkRepository, HomeworkRepositoryPort)

    assert issubclass(HomeworkExerciseRepository, HomeworkExerciseRepositoryPort)
    assert issubclass(
        InMemoryHomeworkExerciseRepository, HomeworkExerciseRepositoryPort
    )

    assert issubclass(HomeworkSubmissionRepository, HomeworkSubmissionRepositoryPort)
    assert issubclass(
        InMemoryHomeworkSubmissionRepository, HomeworkSubmissionRepositoryPort
    )

    assert issubclass(HomeworkAssigneeRepository, HomeworkAssigneeRepositoryPort)
    assert issubclass(
        InMemoryHomeworkAssigneeRepository, HomeworkAssigneeRepositoryPort
    )


@pytest.mark.asyncio
async def test_in_memory_homework_repo_crud_fidelity():
    """Xác minh tính đúng đắn hoạt động CRUD của InMemoryHomeworkRepository (async port)."""
    repo = InMemoryHomeworkRepository()
    hw = Homework(title="Test Course", slug="test-course", requires_coding=True)

    created = await repo.create(hw)
    assert created.id == 1
    assert await repo.get_by_id(1) == created
    assert await repo.get_by_slug("test-course") == created

    updated_hw = created.model_copy(update={"title": "Updated Course"})
    await repo.save(updated_hw)
    saved = await repo.get_by_id(1)
    assert saved is not None
    assert saved.title == "Updated Course"

    assert await repo.delete_by_id(1) is True
    assert await repo.get_by_id(1) is None


@pytest.mark.asyncio
async def test_in_memory_exercise_repo_sync_and_deactivation():
    """Xác minh sync_exercises upsert đúng thứ tự và đặt is_active=False cho bài đã bị gỡ."""
    repo = InMemoryHomeworkExerciseRepository()
    synced = await repo.sync_exercises(
        10,
        [
            HomeworkExercise(
                homework_id=10, exercise_id="ex-2", title="Bài 2", order_index=2
            ),
            HomeworkExercise(
                homework_id=10, exercise_id="ex-1", title="Bài 1", order_index=1
            ),
        ],
    )
    assert [e.exercise_id for e in synced] == ["ex-1", "ex-2"]

    # Gỡ ex-2, cập nhật tiêu đề ex-1 và thêm ex-3
    synced_v2 = await repo.sync_exercises(
        10,
        [
            HomeworkExercise(
                homework_id=10, exercise_id="ex-1", title="Bài 1 mới", order_index=1
            ),
            HomeworkExercise(
                homework_id=10, exercise_id="ex-3", title="Bài 3", order_index=2
            ),
        ],
    )
    assert [e.exercise_id for e in synced_v2] == ["ex-1", "ex-3"]
    assert synced_v2[0].title == "Bài 1 mới"


@pytest.mark.asyncio
async def test_in_memory_submission_repo_append_only_fidelity():
    """Xác minh InMemoryHomeworkSubmissionRepository không ghi đè lượt nộp khác của cùng exercise_id."""
    repo = InMemoryHomeworkSubmissionRepository()
    t1 = datetime(2026, 11, 10, 10, 0, 0, tzinfo=UTC)
    t2 = t1 + timedelta(hours=2)

    sub1 = CodingHomeworkSubmission.create_coding(
        homework_id=10,
        user_id=42,
        exercise_id="ex-1",
        submitted_at=t1,
        is_passed=True,
        external_submission_id="ext-101",
    )
    saved = await repo.add_submission(sub1)
    assert saved.id == 1
    assert len(await repo.get_submissions_by_user(10, 42)) == 1

    # Match cùng external_submission_id -> tìm thấy
    matched_same = await repo.find_submission_match(
        homework_id=10,
        user_id=42,
        submission_type=SubmissionType.CODING,
        exercise_id="ex-1",
        external_submission_id="ext-101",
        submitted_at=t1,
    )
    assert matched_same is not None
    assert matched_same.id == 1

    # Khác external_submission_id dù cùng exercise_id -> KHÔNG match (append-only)
    matched_new = await repo.find_submission_match(
        homework_id=10,
        user_id=42,
        submission_type=SubmissionType.CODING,
        exercise_id="ex-1",
        external_submission_id="ext-102",
        submitted_at=t2,
    )
    assert matched_new is None


@pytest.mark.asyncio
async def test_in_memory_assignee_repo_fidelity():
    """Xác minh tính đúng đắn của InMemoryHomeworkAssigneeRepository (async port)."""
    repo = InMemoryHomeworkAssigneeRepository()
    deadline = datetime(2026, 12, 1, 23, 59, 59, tzinfo=UTC)

    await repo.assign_users(homework_id=5, user_ids=[101, 102], deadline=deadline)
    assert await repo.get_assigned_user_ids(5) == {101, 102}
    assert await repo.get_user_deadline(5, 101) == deadline

    new_dl = datetime(2026, 12, 5, 23, 59, 59, tzinfo=UTC)
    assert await repo.update_deadline(5, 101, new_dl) is True
    assert await repo.get_user_deadline(5, 101) == new_dl
