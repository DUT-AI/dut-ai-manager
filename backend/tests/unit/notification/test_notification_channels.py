"""
Unit tests for Notification Channel Adapters (InApp, Discord, Zalo, WebPush).
Verifies retry backoff, formatting, and edge cases.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.reminder.domain.entity import PushSubscription
from app.reminder.domain.exceptions import DeadTokenException
from app.shared.infrastructure.notification.channel import ChannelType
from app.shared.infrastructure.notification.discord_channel import (
    DiscordNotificationChannel,
)
from app.shared.infrastructure.notification.in_app_channel import (
    InAppNotificationChannel,
)
from app.shared.infrastructure.notification.web_push_channel import (
    WebPushNotificationChannel,
)
from app.shared.infrastructure.notification.zalo_channel import ZaloNotificationChannel
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.domain.entity import UserEntity as User


@pytest.fixture
def sample_user():
    return User(
        id=1,
        email="student@dut.udn.vn",
        name="Lê Văn B",
        discord_id="987654321",
        zalo_bot_id="zalo_987",
    )


@pytest.fixture
def sample_payload():
    return NotificationPayload(
        user_id=1,
        title="Thông Báo Kiểm Tra",
        content="Nội dung kiểm tra hệ thống",
        category=NotificationCategory.HOMEWORK,
        level=NotificationLevel.INFO,
        action_url="/homework/1",
    )


# ================= InAppNotificationChannel Tests =================


@pytest.mark.asyncio
async def test_in_app_channel_success(sample_user, sample_payload):
    """Kênh In-App lưu thông báo qua async repository và trả về SAVED."""
    mock_repo = MagicMock()
    mock_repo.add = AsyncMock(side_effect=lambda notification: notification)

    channel = InAppNotificationChannel(notification_repo=mock_repo)
    result = await channel.send(sample_user, sample_payload)

    assert result.channel == ChannelType.IN_APP
    assert result.success is True
    assert result.status == "SAVED"
    mock_repo.add.assert_awaited_once()
    saved = mock_repo.add.await_args.args[0]
    assert saved.user_id == sample_user.id
    assert saved.title == sample_payload.title
    assert saved.content == sample_payload.content
    assert saved.category.value == "HOMEWORK"
    assert saved.level.value == "INFO"
    assert saved.action_url == "/homework/1"
    assert saved.is_read is False


@pytest.mark.asyncio
async def test_in_app_channel_error(sample_user, sample_payload):
    """Lỗi repository được bắt thành FAILED, không ném exception ra ngoài."""
    mock_repo = MagicMock()
    mock_repo.add = AsyncMock(side_effect=ValueError("DB Connection Lost"))

    channel = InAppNotificationChannel(notification_repo=mock_repo)
    result = await channel.send(sample_user, sample_payload)

    assert result.success is False
    assert result.status == "FAILED"
    assert "DB Connection Lost" in result.error_message


@pytest.mark.asyncio
async def test_in_app_channel_rejects_user_without_id(sample_payload):
    """Người dùng chưa có ID (chưa lưu) không được ghi thông báo In-App."""
    pending_user = User(id=None, email="draft@dut.udn.vn", name="Chưa lưu")
    mock_repo = MagicMock()
    mock_repo.add = AsyncMock()

    channel = InAppNotificationChannel(notification_repo=mock_repo)
    result = await channel.send(pending_user, sample_payload)

    assert result.success is False
    assert result.status == "FAILED"
    mock_repo.add.assert_not_awaited()


# ================= DiscordNotificationChannel Tests =================


@pytest.mark.asyncio
async def test_discord_channel_no_discord_id(sample_payload):
    user_without_discord = User(
        id=2, email="u2@dut.udn.vn", name="User 2", discord_id=None
    )
    mock_discord_service = MagicMock()

    channel = DiscordNotificationChannel(discord_service=mock_discord_service)
    result = await channel.send(user_without_discord, sample_payload)

    assert result.success is False
    assert result.status == "NO_DISCORD_ID"
    mock_discord_service.send_message_to_user.assert_not_called()


@pytest.mark.asyncio
async def test_discord_channel_dm_blocked(sample_user, sample_payload):
    mock_discord_service = MagicMock()
    mock_discord_service.resolve_emoji_url = AsyncMock(return_value=None)
    mock_discord_service.send_message_to_user = AsyncMock(
        side_effect=Exception("50007: Cannot send messages to this user")
    )

    channel = DiscordNotificationChannel(discord_service=mock_discord_service)
    result = await channel.send(sample_user, sample_payload)

    assert result.success is False
    assert result.status == "DM_BLOCKED"
    # Khi gặp lỗi DM blocked, dừng ngay không retry vô ích
    assert mock_discord_service.send_message_to_user.call_count == 1


@pytest.mark.asyncio
async def test_discord_channel_retry_success(sample_user, sample_payload):
    mock_discord_service = MagicMock()
    mock_discord_service.resolve_emoji_url = AsyncMock(return_value=None)
    # Lần 1 fail tạm thời, lần 2 thành công
    mock_discord_service.send_message_to_user = AsyncMock(
        side_effect=[Exception("Rate limit 429"), True]
    )

    channel = DiscordNotificationChannel(discord_service=mock_discord_service)
    with patch("asyncio.sleep", new_callable=AsyncMock):
        result = await channel.send(sample_user, sample_payload)

    assert result.success is True
    assert result.status == "SENT"
    assert mock_discord_service.send_message_to_user.call_count == 2


# ================= ZaloNotificationChannel Tests =================


@pytest.mark.asyncio
async def test_zalo_channel_no_zalo_id(sample_payload):
    user_without_zalo = User(
        id=3, email="u3@dut.udn.vn", name="User 3", zalo_bot_id=None
    )
    mock_zalo_bot = MagicMock()

    channel = ZaloNotificationChannel(zalo_bot=mock_zalo_bot)
    result = await channel.send(user_without_zalo, sample_payload)

    assert result.success is False
    assert result.status == "NO_ZALO_ID"
    mock_zalo_bot.send_message.assert_not_called()


@pytest.mark.asyncio
async def test_zalo_channel_retry_success(sample_user, sample_payload):
    mock_zalo_bot = MagicMock()
    mock_zalo_bot.send_message = AsyncMock(
        side_effect=[Exception("Network Timeout"), {"message_id": "zalo_msg_1"}]
    )

    channel = ZaloNotificationChannel(zalo_bot=mock_zalo_bot)
    with patch("asyncio.sleep", new_callable=AsyncMock):
        result = await channel.send(sample_user, sample_payload)

    assert result.success is True
    assert result.status == "SENT"
    assert mock_zalo_bot.send_message.call_count == 2


# ================= WebPushNotificationChannel Tests =================


@pytest.fixture
def sample_subscription():
    return PushSubscription(
        id=7,
        user_id=1,
        endpoint="https://fcm.googleapis.com/fcm/send/sample_endpoint_7",
        p256dh="test_p256dh_key",
        auth="test_auth_secret",
        user_agent="Chrome on Android",
        is_active=True,
    )


@pytest.fixture
def mock_push_repo():
    repo = MagicMock()
    repo.get_active_by_user_id = AsyncMock(return_value=[])
    repo.update_last_used = AsyncMock()
    repo.deactivate_endpoint = AsyncMock(return_value=True)
    return repo


@pytest.fixture
def mock_web_push_port():
    web_push = MagicMock()
    web_push.send_notification = AsyncMock(return_value=True)
    return web_push


@pytest.mark.asyncio
async def test_web_push_channel_success(
    sample_user, sample_payload, sample_subscription, mock_push_repo, mock_web_push_port
):
    """Gửi push thành công tới thiết bị đang hoạt động và cập nhật last_used."""
    mock_push_repo.get_active_by_user_id = AsyncMock(return_value=[sample_subscription])
    mock_push_repo.update_last_used = AsyncMock()
    mock_web_push_port.send_notification = AsyncMock(return_value=True)

    channel = WebPushNotificationChannel(
        repository=mock_push_repo, web_push=mock_web_push_port
    )
    result = await channel.send(sample_user, sample_payload)

    assert result.success is True
    assert result.status == "SENT"
    mock_push_repo.get_active_by_user_id.assert_awaited_once_with(sample_user.id)
    mock_web_push_port.send_notification.assert_awaited_once()
    mock_push_repo.update_last_used.assert_awaited_once_with(sample_subscription.id)


@pytest.mark.asyncio
async def test_web_push_channel_no_subscriptions(
    sample_user, sample_payload, mock_push_repo, mock_web_push_port
):
    """Không có thiết bị hoạt động -> NO_SUBSCRIPTION, không gọi WebPushPort."""
    mock_push_repo.get_active_by_user_id = AsyncMock(return_value=[])

    channel = WebPushNotificationChannel(
        repository=mock_push_repo, web_push=mock_web_push_port
    )
    result = await channel.send(sample_user, sample_payload)

    assert result.success is False
    assert result.status == "NO_SUBSCRIPTION"
    mock_web_push_port.send_notification.assert_not_awaited()


@pytest.mark.asyncio
async def test_web_push_channel_dead_token_deactivates_endpoint(
    sample_user, sample_payload, sample_subscription, mock_push_repo, mock_web_push_port
):
    """Dead token (404/410) phải vô hiệu hóa endpoint và tính là thất bại."""
    mock_push_repo.get_active_by_user_id = AsyncMock(return_value=[sample_subscription])
    mock_push_repo.deactivate_endpoint = AsyncMock(return_value=True)
    mock_push_repo.update_last_used = AsyncMock()
    mock_web_push_port.send_notification = AsyncMock(
        side_effect=DeadTokenException("Token 410 Gone")
    )

    channel = WebPushNotificationChannel(
        repository=mock_push_repo, web_push=mock_web_push_port
    )
    result = await channel.send(sample_user, sample_payload)

    assert result.success is False
    assert result.status == "FAILED"
    mock_push_repo.deactivate_endpoint.assert_awaited_once_with(
        sample_subscription.endpoint
    )
    mock_push_repo.update_last_used.assert_not_awaited()


@pytest.mark.asyncio
async def test_web_push_channel_transient_error_counts_failure(
    sample_user, sample_payload, sample_subscription, mock_push_repo, mock_web_push_port
):
    """WebPushPort trả failure (False) -> FAILED, không vô hiệu hóa endpoint."""
    mock_push_repo.get_active_by_user_id = AsyncMock(return_value=[sample_subscription])
    mock_push_repo.deactivate_endpoint = AsyncMock(return_value=True)
    mock_web_push_port.send_notification = AsyncMock(return_value=False)

    channel = WebPushNotificationChannel(
        repository=mock_push_repo, web_push=mock_web_push_port
    )
    result = await channel.send(sample_user, sample_payload)

    assert result.success is False
    assert result.status == "FAILED"
    assert "1" in (result.error_message or "")
    mock_push_repo.deactivate_endpoint.assert_not_awaited()
