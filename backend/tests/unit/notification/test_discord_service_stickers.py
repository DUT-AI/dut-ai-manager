"""Unit tests for Discord custom emoji resolution and category thumbnail mapping."""

from __future__ import annotations

import json
from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import settings
from app.shared.infrastructure.discord_service import DiscordService
from app.shared.infrastructure.notification.discord_channel import (
    DEFAULT_CATEGORY_EMOJIS,
    DiscordNotificationChannel,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationPayload,
)


@dataclass(frozen=True)
class _FakeUser:
    id: int = 1
    name: str = "Test User"
    email: str = "test@dut.vn"
    avatar_url: str | None = None
    discord_id: str | None = "123456789012345678"
    zalo_bot_id: str | None = None


class _FakeResponse:
    def __init__(self, status: int = 200, payload: dict | list | None = None) -> None:
        self.status = status
        self._payload = payload if payload is not None else {"id": "msg-1"}

    async def json(self) -> dict | list:
        return self._payload

    async def text(self) -> str:
        return json.dumps(self._payload)

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


def _make_session(get_responses: list[_FakeResponse] | None = None) -> MagicMock:
    session = MagicMock()
    session.get = MagicMock(side_effect=get_responses or [])
    return session


def test_every_notification_category_has_default_emojis() -> None:
    for category in NotificationCategory:
        assert category in DEFAULT_CATEGORY_EMOJIS
        assert len(DEFAULT_CATEGORY_EMOJIS[category]) >= 1


@pytest.mark.asyncio
async def test_resolve_emoji_url_fetches_and_caches_guild_emojis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = DiscordService()
    service._emoji_cache.clear()
    service._resolved_guild_id = None
    monkeypatch.setattr(settings, "DISCORD_GUILD_ID", "guild-123")

    session = _make_session(
        get_responses=[
            _FakeResponse(
                status=200,
                payload=[
                    {
                        "id": "1584471817446232179",
                        "name": "gatohappy_meme",
                        "animated": True,
                    },
                    {
                        "id": "1584472122925916170",
                        "name": "sad_cat",
                        "animated": False,
                    },
                ],
            )
        ]
    )
    monkeypatch.setattr(service, "_get_session", lambda: session)

    gif_url = await service.resolve_emoji_url("gatohappy-meme")
    png_url = await service.resolve_emoji_url("sad_cat")
    missing_url = await service.resolve_emoji_url("does_not_exist")

    assert gif_url is not None and gif_url.endswith("/1584471817446232179.gif?size=128")
    assert png_url is not None and png_url.endswith("/1584472122925916170.png?size=128")
    assert missing_url is None
    assert session.get.call_count == 1


@pytest.mark.asyncio
async def test_channel_attaches_random_category_emoji_thumbnail_in_room() -> None:
    fake_emoji_url = "emoji-cdn://policecat.png"
    discord_service = MagicMock()
    discord_service.resolve_emoji_url = AsyncMock(return_value=fake_emoji_url)
    discord_service.send_message_to_room = AsyncMock(return_value={"id": "msg-5"})

    channel = DiscordNotificationChannel(discord_service)
    payload = NotificationPayload(
        user_id=1,
        title="Vi phạm",
        content="Bạn có 1 vi phạm mới",
        category=NotificationCategory.VIOLATION,
    )

    result = await channel.send_room("room-1", payload)

    assert result.success is True
    chosen_name = discord_service.resolve_emoji_url.await_args.args[0]
    assert chosen_name in DEFAULT_CATEGORY_EMOJIS[NotificationCategory.VIOLATION]
    call_kwargs = discord_service.send_message_to_room.await_args.kwargs
    assert call_kwargs["embed"]["thumbnail"] == {"url": fake_emoji_url}


@pytest.mark.asyncio
async def test_channel_uses_explicit_emoji_name_override_in_dm() -> None:
    fake_emoji_url = "emoji-cdn://sigma_cat.png"
    discord_service = MagicMock()
    discord_service.resolve_emoji_url = AsyncMock(return_value=fake_emoji_url)
    discord_service.send_message_to_user = AsyncMock(return_value={"id": "msg-6"})

    channel = DiscordNotificationChannel(discord_service)
    payload = NotificationPayload(
        user_id=1,
        title="Điểm cộng",
        content="Chúc mừng bạn nhận điểm cộng",
        category=NotificationCategory.BONUS_POINT,
        emoji_name="sigma_cat",
    )

    result = await channel.send(_FakeUser(), payload)

    assert result.success is True
    discord_service.resolve_emoji_url.assert_awaited_once_with("sigma_cat")
    call_kwargs = discord_service.send_message_to_user.await_args.kwargs
    assert call_kwargs["embed"]["thumbnail"] == {"url": fake_emoji_url}
