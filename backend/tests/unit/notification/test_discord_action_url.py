"""Discord embed links must be absolute http(s) URLs.

Discord emits a validation warning when ``embeds[0].url`` is a frontend-relative
path such as ``/violations``; notifications store relative paths on purpose for
in-app/web-push navigation, so the Discord channel expands them.
"""

from unittest.mock import MagicMock

from app.core.config import settings
from app.shared.infrastructure.notification.discord_channel import (
    DiscordNotificationChannel,
    resolve_action_url,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)


def _payload(action_url: str | None) -> NotificationPayload:
    return NotificationPayload(
        user_id=31,
        title="⚠️ THÔNG BÁO VI PHẠM MỚI",
        content="Bạn vừa bị ghi nhận một vi phạm mới.",
        category=NotificationCategory.VIOLATION,
        level=NotificationLevel.CRITICAL,
        action_url=action_url,
    )


def _channel() -> DiscordNotificationChannel:
    return DiscordNotificationChannel(MagicMock())


def test_resolve_action_url_expands_relative_path() -> None:
    assert resolve_action_url("/violations") == (
        f"{settings.FRONTEND_HOST.rstrip('/')}/violations"
    )


def test_resolve_action_url_keeps_absolute_url() -> None:
    assert resolve_action_url("https://manage.dutai.io.vn/violations?page=2") == (
        "https://manage.dutai.io.vn/violations?page=2"
    )


def test_resolve_action_url_handles_empty_values() -> None:
    assert resolve_action_url(None) is None
    assert resolve_action_url("") is None
    assert resolve_action_url("   ") is None


def test_discord_embed_uses_absolute_action_url() -> None:
    embed = _channel()._build_discord_embed(_payload("/violations"))

    assert embed["url"] == f"{settings.FRONTEND_HOST.rstrip('/')}/violations"


def test_discord_embed_omits_url_without_action_url() -> None:
    embed = _channel()._build_discord_embed(_payload(None))

    assert "url" not in embed
