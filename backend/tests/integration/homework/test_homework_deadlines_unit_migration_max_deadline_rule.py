"""
Integration tests for the Max Deadline Rule (Bảo lưu quyền lợi tối đa) and hard
delete cascade, migrated from ``tests/unit/homework/test_homework_max_deadline_rule.py``.

The original tests drove ``HomeworkRepository`` / ``HomeworkAssigneeRepository``
with a synchronous SQLite ``Session``. Both repositories are now fully async
(``AsyncSession``-based), so these DB-level tests belong to the integration
suite and run against the isolated PostgreSQL database via
``async_session_factory`` (see tests/integration/conftest.py).
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.homework.application.commands import DeleteHomeworkCommandHandler
from app.homework.domain.entity import Homework
from app.homework.infrastructure.homework_assignee_repository import (
    HomeworkAssigneeRepository,
)
from app.homework.infrastructure.homework_repository import HomeworkRepository
from app.homework.infrastructure.model import HomeworkAssigneeModel
from app.shared.infrastructure.unit_of_work import SqlAlchemyAsyncUnitOfWork

pytestmark = pytest.mark.asyncio


async def _create_homework(session: AsyncSession, title: str, slug: str) -> int:
    hw = await HomeworkRepository(session).create(Homework(title=title, slug=slug))
    assert hw.id is not None
    return int(hw.id)


async def test_sync_assignees_preserves_extended_deadline(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """
    Test Case 1: Học sinh A có hạn hoãn 15/11, học sinh B có hạn gốc 10/11.
    Admin cập nhật deadline chung lớp thành 12/11:
    - B được nâng lên 12/11 (12/11 > 10/11).
    - A giữ nguyên 15/11 (12/11 < 15/11, không bị đè bẹp hạn hoãn).
    """
    async with async_session_factory() as session:
        hw_id = await _create_homework(session, "HW 1", "hw-1")
        repo = HomeworkAssigneeRepository(session)
        uid_a = 101  # Đã xin hoãn
        uid_b = 102  # Chưa xin hoãn

        initial_base = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
        postponed_dl = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)

        # Khởi tạo ban đầu
        await repo.assign_users(hw_id, [uid_a, uid_b], initial_base)
        # Học sinh A xin hoãn thành công tới 15/11
        await repo.update_deadline(hw_id, uid_a, postponed_dl)

        expected_a = await repo.get_user_deadline(hw_id, uid_a)
        assert expected_a is not None

        # Admin cập nhật hạn lớp lên 12/11
        new_class_dl = datetime(2026, 11, 12, 12, 0, tzinfo=UTC)
        await repo.sync_assignees(hw_id, [uid_a, uid_b], default_deadline=new_class_dl)

        # Học sinh A không bị kéo lùi về 12/11 (vẫn giữ hạn hoãn 15/11)
        assert await repo.get_user_deadline(hw_id, uid_a) == expected_a
        # Học sinh B được nâng lên hạn mới 12/11 (> initial_base)
        assert await repo.get_user_deadline(hw_id, uid_b) > initial_base
        assert await repo.get_user_deadline(
            hw_id, uid_a
        ) > await repo.get_user_deadline(hw_id, uid_b)


async def test_sync_assignees_elevates_when_class_deadline_is_farther(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """
    Test Case 2: Cả lớp được dời hạn lên 20/11 (xa hơn cả hạn hoãn 15/11 của A):
    - Cả A và B đều được nâng lên 20/11 để hưởng quyền lợi chung của lớp.
    """
    async with async_session_factory() as session:
        hw_id = await _create_homework(session, "HW 2", "hw-2")
        repo = HomeworkAssigneeRepository(session)
        uid_a = 201

        postponed_dl = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
        await repo.assign_users(hw_id, [uid_a], postponed_dl)
        prev_dl = await repo.get_user_deadline(hw_id, uid_a)
        assert prev_dl is not None

        farther_dl = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
        await repo.sync_assignees(hw_id, [uid_a], default_deadline=farther_dl)

        new_dl = await repo.get_user_deadline(hw_id, uid_a)
        assert new_dl is not None
        assert new_dl > prev_dl


async def test_sync_assignees_force_override_works(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """
    Test Case 3: Khi Admin cố tình ép ghi đè toàn bộ (force_override=True),
    deadline của mọi học sinh bị reset theo hạn mới kể cả hạn hoãn.
    """
    async with async_session_factory() as session:
        hw_id = await _create_homework(session, "HW 3", "hw-3")
        repo = HomeworkAssigneeRepository(session)
        uid_a = 301

        postponed_dl = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
        await repo.assign_users(hw_id, [uid_a], postponed_dl)
        prev_dl = await repo.get_user_deadline(hw_id, uid_a)
        assert prev_dl is not None

        forced_dl = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
        await repo.sync_assignees(
            hw_id, [uid_a], default_deadline=forced_dl, force_override=True
        )

        # Khi ép ghi đè, deadline bị rút ngắn về 10/11 (< prev_dl 15/11)
        new_dl = await repo.get_user_deadline(hw_id, uid_a)
        assert new_dl is not None
        assert new_dl < prev_dl


async def test_hard_delete_homework_cascades_and_removes_assignees(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """
    Test Case 5: Xóa cứng (Hard Delete) bài tập sẽ tự động Cascade xóa sạch
    toàn bộ assignees trong cơ sở dữ liệu. Không còn bản ghi mồ côi.
    """
    async with async_session_factory() as session:
        hw_repo = HomeworkRepository(session)
        assignee_repo = HomeworkAssigneeRepository(session)

        # 1. Tạo bài tập
        created_hw = await hw_repo.create(
            Homework(
                title="Bài tập Cấu trúc dữ liệu",
                slug="dsa-01",
                requires_coding=True,
                requires_game=False,
            )
        )
        hw_id = created_hw.id
        assert hw_id is not None

        # 2. Gán 3 học viên vào bài tập
        dl = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
        await assignee_repo.assign_users(hw_id, [501, 502, 503], dl)
        assert await assignee_repo.get_assigned_user_ids(hw_id) == {501, 502, 503}
        await session.commit()

        # 3. Thực hiện Hard Delete qua Use Case (uow dùng chính session đang mở)
        uow = SqlAlchemyAsyncUnitOfWork(async_session_factory, session=session)
        del_uc = DeleteHomeworkCommandHandler(HomeworkRepository(session), uow)
        result = await del_uc.execute(hw_id)
        assert result is True

        # 4. Kiểm tra bài tập đã bị xóa hoàn toàn khỏi DB
        assert await hw_repo.get_by_id(hw_id) is None

        # 5. Kiểm tra toàn bộ assignees bị Cascade xóa sạch
        assert await assignee_repo.get_assigned_user_ids(hw_id) == set()
        remaining_rows = (
            await session.scalars(
                select(HomeworkAssigneeModel).where(
                    HomeworkAssigneeModel.homework_id == hw_id
                )
            )
        ).all()
        assert len(remaining_rows) == 0
