"""Unit tests for notification deletion and cleanup command handlers."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from app.core.principal import AuthPrincipal, PrincipalType
from app.reminder.application.commands import (
    DeleteAllReadNotificationsCommandHandler,
    DeleteNotificationCommandHandler,
)


def _make_uow() -> AsyncMock:
    uow = AsyncMock()
    uow.__aenter__.return_value = uow
    uow.__aexit__.return_value = None
    return uow


def _actor(user_id: int = 10) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"User {user_id}",
        is_superuser=False,
    )


@pytest.mark.asyncio
async def test_delete_notification_respects_ownership_and_commits() -> None:
    repo = AsyncMock()
    repo.delete_by_id_and_user.side_effect = [False, True]
    uow = _make_uow()
    handler = DeleteNotificationCommandHandler(repository=repo, uow=uow)

    assert await handler.execute(notification_id=42, actor=_actor(99)) is False
    assert await handler.execute(notification_id=42, actor=_actor(10)) is True
    assert uow.commit.await_count == 2


@pytest.mark.asyncio
async def test_delete_all_read_notifications_commits_deleted_count() -> None:
    repo = AsyncMock()
    repo.delete_read_by_user.return_value = 4
    uow = _make_uow()
    handler = DeleteAllReadNotificationsCommandHandler(repository=repo, uow=uow)

    deleted = await handler.execute(actor=_actor(10))

    assert deleted == 4
    repo.delete_read_by_user.assert_awaited_once_with(10)
    uow.commit.assert_awaited_once()
