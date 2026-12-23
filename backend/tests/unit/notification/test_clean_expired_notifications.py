"""Unit tests for ``CleanExpiredNotificationsCommandHandler`` (TTL housekeeping)."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.reminder.application.commands.clean_expired_notifications import (
    CleanExpiredNotificationsCommandHandler,
)
from tests.fixtures.async_uow import FakeAsyncUnitOfWork


@pytest.mark.asyncio
async def test_clean_expired_notifications_commits_deleted_count(
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    repository = MagicMock()
    repository.delete_read_before = AsyncMock(return_value=15)

    handler = CleanExpiredNotificationsCommandHandler(repository, fake_uow)
    result = await handler.execute(retention_days=30)

    assert result == 15
    repository.delete_read_before.assert_awaited_once()
    cutoff_arg = repository.delete_read_before.await_args.args[0]
    now = datetime.now(UTC)
    # Cutoff phải xấp xỉ 30 ngày trước
    assert (now - cutoff_arg).days == 30
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_clean_expired_notifications_default_retention_is_30_days(
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    repository = MagicMock()
    repository.delete_read_before = AsyncMock(return_value=0)

    handler = CleanExpiredNotificationsCommandHandler(repository, fake_uow)
    result = await handler.execute()

    assert result == 0
    cutoff_arg = repository.delete_read_before.await_args.args[0]
    now = datetime.now(UTC)
    assert (now - cutoff_arg).days == 30
    assert fake_uow.entered == 1


@pytest.mark.asyncio
async def test_clean_expired_notifications_rolls_back_on_repository_error(
    fake_uow: FakeAsyncUnitOfWork,
) -> None:
    """Repository lỗi phải đóng scope (``__aexit__``) và không commit."""
    repository = MagicMock()
    repository.delete_read_before = AsyncMock(side_effect=RuntimeError("db down"))

    handler = CleanExpiredNotificationsCommandHandler(repository, fake_uow)

    with pytest.raises(RuntimeError):
        await handler.execute(retention_days=7)

    assert fake_uow.commits == 0
    assert fake_uow.exited and fake_uow.exited[-1][0] is RuntimeError
