"""Unit tests for US3: dual deadlines in submission status, unassigned report separation, and RBAC."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock

import pytest

from app.core.permissions import HomeworkPermission
from app.homework.application.queries import (
    GetHomeworkSubmissionStatusQueryHandler,
    GetUnsubmittedHomeworkReportQueryHandler,
)
from app.homework.controller import _ensure_manage_or_self
from app.homework.domain.entity import Homework as HomeworkEntity
from app.homework.domain.value_objects import AssigneeUserInfo
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
    InMemoryHomeworkSubmissionRepository,
)
from app.shared.domain.exceptions import ForbiddenError
from app.user.contracts import UserQueryPort
from tests.fixtures.homework_fixtures import make_exercise


@dataclass
class _StubUserSummary:
    id: int
    name: str
    email: str
    avatar_url: str | None = None


class _StubUserQuery:
    def __init__(self, users: dict[int, _StubUserSummary]) -> None:
        self._users = users

    async def list_active_user_ids(self) -> list[int]:
        return list(self._users.keys())

    async def get_summaries_by_ids(
        self, user_ids: list[int]
    ) -> dict[int, _StubUserSummary]:
        return {uid: self._users[uid] for uid in user_ids if uid in self._users}


@pytest.mark.asyncio
async def test_submission_status_exposes_dual_deadlines_and_extension_flag(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
) -> None:
    common_dl = datetime(2026, 12, 20, 16, 59, 0, tzinfo=UTC)
    extended_dl = common_dl + timedelta(days=3)

    await in_memory_homework_repo.save(
        HomeworkEntity(
            id=1,
            title="Dual Deadline Tracking",
            slug="dual-dl",
            deadline=common_dl,
            requires_coding=True,
            requires_game=False,
        )
    )
    await in_memory_exercise_repo.sync_exercises(1, [make_exercise(1, "ex-1", "Ex 1", 1)])
    in_memory_assignee_repo.set_assignees(
        1,
        [
            AssigneeUserInfo(user_id=10, name="Student A", avatar_url=None, deadline=common_dl),
            AssigneeUserInfo(user_id=20, name="Student B", avatar_url=None, deadline=extended_dl),
        ],
        default_deadline=common_dl,
    )

    user_query = _StubUserQuery(
        {
            10: _StubUserSummary(id=10, name="Student A", email="a@dut.udn.vn"),
            20: _StubUserSummary(id=20, name="Student B", email="b@dut.udn.vn"),
        }
    )
    handler = GetHomeworkSubmissionStatusQueryHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        user_query=cast(UserQueryPort, user_query),
    )
    res = await handler.execute(1)

    assert res is not None
    assert res.homework_deadline == common_dl
    by_user = {s.user_id: s for s in res.students}
    assert by_user[10].deadline == common_dl
    assert by_user[10].is_deadline_extended is False
    assert by_user[20].deadline == extended_dl
    assert by_user[20].is_deadline_extended is True


@pytest.mark.asyncio
async def test_unsubmitted_report_separates_unassigned_students_with_assigned_count(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
) -> None:
    dl = datetime(2026, 12, 25, 16, 59, 0, tzinfo=UTC)
    await in_memory_homework_repo.save(
        HomeworkEntity(id=1, title="HW 1", slug="hw-1", deadline=dl, requires_coding=True)
    )
    await in_memory_exercise_repo.sync_exercises(1, [make_exercise(1, "ex-1", "Ex 1", 1)])
    in_memory_assignee_repo.set_assignees(
        1,
        [AssigneeUserInfo(user_id=1, name="Assigned User", avatar_url=None, deadline=dl)],
        default_deadline=dl,
    )

    user_query = _StubUserQuery(
        {
            1: _StubUserSummary(id=1, name="Assigned User", email="a@dut.udn.vn"),
            2: _StubUserSummary(id=2, name="Unassigned User", email="b@dut.udn.vn"),
        }
    )

    handler = GetUnsubmittedHomeworkReportQueryHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        user_query=cast(UserQueryPort, user_query),
    )
    rows = await handler.execute()
    by_user = {r.user_id: r for r in rows}

    assert by_user[1].assigned_count == 1
    assert by_user[1].unsubmitted_count == 1
    assert by_user[2].assigned_count == 0
    assert by_user[2].unsubmitted_count == 0


def test_rbac_ensure_manage_or_self_blocks_cross_user_student_access() -> None:
    student = MagicMock()
    student.user_id = 10
    student.has_permission.return_value = False

    _ensure_manage_or_self(student, 10)

    with pytest.raises(ForbiddenError):
        _ensure_manage_or_self(student, 99)

    admin = MagicMock()
    admin.user_id = 1
    admin.has_permission.side_effect = lambda p: p == HomeworkPermission.MANAGE.value
    _ensure_manage_or_self(admin, 99)
