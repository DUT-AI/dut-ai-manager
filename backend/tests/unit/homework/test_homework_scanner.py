"""
Unit tests for HomeworkTaskScanner ensuring partially submitted homeworks are
not skipped. The scanner now consumes only ``HomeworkQueryPort`` +
``UserQueryPort``; the query port is backed by the real SSOT
``GetUnsubmittedHomeworksForUserQueryHandler`` running on In-Memory repos
(Zero-Mock), so the "partial submission is never skipped" rule is exercised
end-to-end at application level.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.principal import AuthPrincipal
from app.homework.application.queries import (
    GetUnsubmittedHomeworksForUserQueryHandler,
)
from app.homework.contracts import HomeworkSummaryDto, UserHomeworkComplianceDto
from app.homework.domain.entity import Homework, HomeworkSubmission, SubmissionType
from app.homework.domain.value_objects import AssigneeUserInfo
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
    InMemoryHomeworkSubmissionRepository,
)
from app.reminder.application.scanners.homework_scanner import HomeworkTaskScanner
from tests.fixtures.homework_fixtures import make_exercise


class _HomeworkQueryAdapter:
    """Adapts the SSOT unsubmitted-homework query to HomeworkQueryPort."""

    def __init__(
        self,
        homework_repo: InMemoryHomeworkRepository,
        assignee_repo: InMemoryHomeworkAssigneeRepository,
        unsubmitted_uc: GetUnsubmittedHomeworksForUserQueryHandler,
    ) -> None:
        self._homework_repo = homework_repo
        self._assignee_repo = assignee_repo
        self._unsubmitted_uc = unsubmitted_uc

    async def get_homework_for_user(
        self, homework_id: int, user_id: int
    ) -> HomeworkSummaryDto | None:
        hw = await self._homework_repo.get_by_id(homework_id)
        if hw is None or hw.id is None:
            return None
        deadline = await self._assignee_repo.get_user_deadline(homework_id, user_id)
        return HomeworkSummaryDto(id=hw.id, title=hw.title, assignee_deadline=deadline)

    async def list_unsubmitted_for_actor(
        self, principal: AuthPrincipal, target_user_id: int
    ) -> list[UserHomeworkComplianceDto]:
        items = await self._unsubmitted_uc.execute(target_user_id)
        compliance: list[UserHomeworkComplianceDto] = []
        for item in items:
            assert item.deadline is not None  # assignee deadline always seeded
            compliance.append(
                UserHomeworkComplianceDto(
                    homework_id=item.id,
                    user_id=target_user_id,
                    deadline=item.deadline,
                    is_submitted=False,
                )
            )
        return compliance


class _UserQueryAdapter:
    def __init__(self, active_user_ids: list[int]) -> None:
        self._active_user_ids = active_user_ids

    async def list_active_user_ids(self) -> list[int]:
        return self._active_user_ids


@pytest.mark.asyncio
async def test_scanner_includes_partially_submitted_homework(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
):
    """Kiểm tra học sinh mới làm 1/2 bài coding thì scanner KHÔNG bỏ qua mà tạo reminder; bài đã hoàn thành bị bỏ qua."""
    now = datetime(2026, 11, 15, 10, 0, 0, tzinfo=UTC)
    deadline = now + timedelta(hours=4)

    hw = Homework(
        id=1,
        title="Bài tập có 2 bài con",
        requires_coding=True,
        requires_game=False,
    )
    await in_memory_homework_repo.save(hw)
    await in_memory_exercise_repo.sync_exercises(
        1, [make_exercise(1, "ex-1", "Ex 1", 1), make_exercise(1, "ex-2", "Ex 2", 2)]
    )

    # Bài thứ hai đã hoàn thành 100% trước hạn -> phải bị loại khỏi candidates.
    await in_memory_homework_repo.save(
        Homework(
            id=2, title="Bài tập đã nộp đủ", requires_coding=True, requires_game=False
        )
    )
    await in_memory_exercise_repo.sync_exercises(
        2, [make_exercise(2, "ex-9", "Ex 9", 1)]
    )

    in_memory_assignee_repo.set_assignees(
        1,
        [
            AssigneeUserInfo(
                user_id=10,
                deadline=deadline,
                name="Test User",
                avatar_url=None,
            )
        ],
        default_deadline=deadline,
    )
    in_memory_assignee_repo.set_assignees(
        2,
        [
            AssigneeUserInfo(
                user_id=10,
                deadline=deadline,
                name="Test User",
                avatar_url=None,
            )
        ],
        default_deadline=deadline,
    )

    # Học sinh mới nộp 1/2 bài của homework 1 (homework 2 nộp đủ).
    await in_memory_submission_repo.add_submission(
        HomeworkSubmission(
            id=2,
            homework_id=1,
            user_id=10,
            submission_type=SubmissionType.CODING,
            exercise_id="ex-1",
            is_passed=True,
            submitted_at=now - timedelta(hours=1),
        )
    )
    await in_memory_submission_repo.add_submission(
        HomeworkSubmission(
            id=3,
            homework_id=2,
            user_id=10,
            submission_type=SubmissionType.CODING,
            exercise_id="ex-9",
            is_passed=True,
            submitted_at=now - timedelta(hours=1),
        )
    )

    unsubmitted_uc = GetUnsubmittedHomeworksForUserQueryHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
    )
    scanner = HomeworkTaskScanner(
        homework_query=_HomeworkQueryAdapter(
            in_memory_homework_repo, in_memory_assignee_repo, unsubmitted_uc
        ),  # type: ignore[arg-type]
        user_query=_UserQueryAdapter([10]),  # type: ignore[arg-type]
    )

    candidates = await scanner.scan_pending_tasks(now)

    assert len(candidates) == 1
    assert candidates[0].task_id == 1
    assert candidates[0].user_id == 10
    assert candidates[0].task_title == "Bài tập có 2 bài con"
    assert candidates[0].stages
