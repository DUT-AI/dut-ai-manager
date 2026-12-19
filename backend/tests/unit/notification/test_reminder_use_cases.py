"""Unit tests for reminder notification handlers, countdown stages, and dispatcher rules."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.principal import AuthPrincipal, PrincipalType
from app.reminder.application.commands import (
    MarkAllNotificationsReadCommandHandler,
    MarkNotificationReadCommandHandler,
)
from app.reminder.application.queries import (
    GetUnreadCountQueryHandler,
    ListMyNotificationsQueryHandler,
)
from app.reminder.domain.entity import (
    Notification,
    NotificationCategory,
    NotificationLevel,
    ReminderStage,
)
from app.shared.infrastructure.notification.dispatcher import (
    UnifiedNotificationDispatcher,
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


@pytest.fixture
def sample_notification() -> Notification:
    return Notification(
        id=1,
        user_id=10,
        title="Nhắc nhở bài tập",
        content="Nội dung nhắc nhở",
        category=NotificationCategory.HOMEWORK,
        level=NotificationLevel.WARNING,
        action_url="/dashboard/my-homeworks",
        is_read=False,
        created_at=datetime(2026, 10, 21, 10, 0, 0, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_list_my_notifications_query_handler(
    sample_notification: Notification,
) -> None:
    repo = AsyncMock()
    repo.get_user_notifications.return_value = ([sample_notification], 1)
    handler = ListMyNotificationsQueryHandler(repo)

    items, total = await handler.execute(_actor(10), page=1, page_size=20)

    assert total == 1
    assert len(items) == 1
    assert items[0].id == 1
    assert items[0].title == "Nhắc nhở bài tập"
    repo.get_user_notifications.assert_awaited_once_with(
        10, category=None, is_read=None, page=1, page_size=20
    )


@pytest.mark.asyncio
async def test_get_unread_count_query_handler() -> None:
    repo = AsyncMock()
    repo.get_unread_count.return_value = 5
    handler = GetUnreadCountQueryHandler(repo)

    res = await handler.execute(_actor(10))

    assert res.unread_count == 5
    repo.get_unread_count.assert_awaited_once_with(10)


@pytest.mark.asyncio
async def test_mark_notification_read_command_handler(
    sample_notification: Notification,
) -> None:
    sample_notification.is_read = True
    repo = AsyncMock()
    repo.mark_as_read.return_value = sample_notification
    uow = _make_uow()
    handler = MarkNotificationReadCommandHandler(repo, uow)

    res = await handler.execute(notification_id=1, actor=_actor(10))

    assert res is not None
    assert res.is_read is True
    repo.mark_as_read.assert_awaited_once_with(1, 10)
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_mark_all_notifications_read_command_handler() -> None:
    repo = AsyncMock()
    repo.mark_all_as_read.return_value = 3
    uow = _make_uow()
    handler = MarkAllNotificationsReadCommandHandler(repo, uow)

    res = await handler.execute(_actor(10))

    assert res == 3
    repo.mark_all_as_read.assert_awaited_once_with(10)
    uow.commit.assert_awaited_once()


def test_calculate_matching_stages_pure_countdown_offsets() -> None:
    """Kiểm tra calculate_matching_stages chỉ trả về 3 mốc đếm ngược: 24h, 4h, 1h."""
    now = datetime(2026, 11, 4, 10, 0, 0)

    assert ReminderStage.calculate_matching_stages(
        deadline=now + timedelta(hours=24), now=now
    ) == [ReminderStage.OFFSET_1D]
    assert ReminderStage.calculate_matching_stages(
        deadline=now + timedelta(hours=4), now=now
    ) == [ReminderStage.OFFSET_4H]
    assert ReminderStage.calculate_matching_stages(
        deadline=now + timedelta(hours=1), now=now
    ) == [ReminderStage.OFFSET_1H]
    assert (
        ReminderStage.calculate_matching_stages(
            deadline=now + timedelta(hours=48), now=now
        )
        == []
    )
    assert (
        ReminderStage.calculate_matching_stages(
            deadline=now + timedelta(hours=12), now=now
        )
        == []
    )


def test_calculate_matching_stages_no_fixed_hours() -> None:
    """Kiểm tra vào các khung giờ cố định cũ không sinh mốc cố định nếu không khớp offset."""
    for hour, minute in ((8, 0), (12, 0), (19, 30), (22, 0)):
        now = datetime(2026, 11, 4, hour, minute, 0)
        assert (
            ReminderStage.calculate_matching_stages(
                deadline=now + timedelta(hours=8), now=now
            )
            == []
        )


def test_reminder_stage_is_critical() -> None:
    """Kiểm tra chỉ có OFFSET_1H là critical."""
    assert ReminderStage.OFFSET_1H.is_critical is True
    assert ReminderStage.OFFSET_4H.is_critical is False
    assert ReminderStage.OFFSET_1D.is_critical is False
    assert ReminderStage.FIXED_2200.is_critical is False


def test_zalo_channel_excluded_from_dispatcher_external_channels() -> None:
    """Kiểm tra UnifiedNotificationDispatcher loại Zalo khỏi _external_channels."""
    mock_user_repo = MagicMock()
    mock_in_app = MagicMock()
    mock_discord = MagicMock()
    mock_zalo = MagicMock()
    mock_web_push = MagicMock()

    dispatcher = UnifiedNotificationDispatcher(
        user_repo=mock_user_repo,
        in_app_channel=mock_in_app,
        discord_channel=mock_discord,
        zalo_channel=mock_zalo,
        web_push_channel=mock_web_push,
    )

    assert mock_zalo not in dispatcher._external_channels
    assert dispatcher._external_channels == [mock_discord, mock_web_push]
