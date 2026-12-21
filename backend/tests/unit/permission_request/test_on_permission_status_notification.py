"""Unit tests for OnPermissionStatusNotificationHandler and Discord room dispatch."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.config import settings
from app.permission_request.application.event_handlers import (
    OnPermissionStatusNotificationHandler,
)
from app.shared.domain.outbox import OutboxEventRecord, OutboxStatus
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.notification.channel import (
    ChannelDeliveryResult,
    ChannelType,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.contracts import UserContactDto, UserSummaryDto


def _make_record(event_type: str, payload: dict) -> OutboxEventRecord:
    now = datetime.now(UTC)
    return OutboxEventRecord(
        id=uuid4(),
        aggregate_type="permission_request",
        aggregate_id=str(payload.get("request_id", 1)),
        event_type=event_type,
        payload=payload,
        status=OutboxStatus.PENDING,
        retry_count=0,
        max_retries=5,
        available_at=now,
        created_at=now,
    )


def _mock_user_query(user_id: int = 10, name: str = "Nguyen Van A") -> MagicMock:
    query = MagicMock()
    query.get_summary = AsyncMock(
        return_value=UserSummaryDto(
            id=user_id,
            name=name,
            email="a@dut.vn",
            avatar_url=None,
            timezone="Asia/Ho_Chi_Minh",
            is_active=True,
        )
    )
    query.get_contact = AsyncMock(
        return_value=UserContactDto(
            id=user_id,
            name=name,
            email="a@dut.vn",
            discord_id="123456789",
            zalo_id=None,
            timezone="Asia/Ho_Chi_Minh",
            is_active=True,
        )
    )
    return query


@pytest.mark.asyncio
async def test_submitted_event_notifies_user_and_discord_room(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "DISCORD_PERMISSION_ROOM_ID", "999888777")
    user_query = _mock_user_query(user_id=10, name="Nguyen Van A")
    dispatcher = MagicMock()
    dispatcher.dispatch = AsyncMock(return_value={})
    dispatcher.dispatch_room = AsyncMock(
        return_value=ChannelDeliveryResult(
            channel=ChannelType.DISCORD, success=True, status="SENT"
        )
    )

    handler = OnPermissionStatusNotificationHandler(user_query, dispatcher)
    record = _make_record(
        "permission_request.submitted.v1",
        {
            "request_id": 42,
            "user_id": 10,
            "category": "LATE",
            "note": "Bị kẹt xe đột xuất",
            "start_time": "2026-12-21T10:30:00Z",
        },
    )

    await handler.handle(record)

    dispatcher.dispatch.assert_awaited_once()
    dispatcher.dispatch_room.assert_awaited_once()
    call_kwargs = dispatcher.dispatch_room.await_args.kwargs
    assert call_kwargs["room_id"] == "999888777"

    room_payload: NotificationPayload = call_kwargs["payload"]
    assert room_payload.title == "📋 ĐƠN XIN PHÉP MỚI: XIN ĐI TRỄ"
    assert "Nguyen Van A" in room_payload.content
    assert "#42" in room_payload.content
    assert room_payload.category == NotificationCategory.PERMISSION_REQUEST
    assert room_payload.level == NotificationLevel.WARNING
    assert room_payload.image_asset == "anh-nhac-em-meme-9.webp"
    assert room_payload.action_url == "/permissions"
    assert room_payload.fields == [
        {"name": "👤 Người yêu cầu", "value": "Nguyen Van A", "inline": True},
        {"name": "⏰ Thời gian/Hạn", "value": "21/12/2026 17:30", "inline": True},
        {"name": "📝 Lý do", "value": "Bị kẹt xe đột xuất", "inline": False},
    ]


@pytest.mark.asyncio
async def test_submitted_event_skips_room_when_room_id_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "DISCORD_PERMISSION_ROOM_ID", "")
    user_query = _mock_user_query()
    dispatcher = MagicMock()
    dispatcher.dispatch = AsyncMock(return_value={})
    dispatcher.dispatch_room = AsyncMock()

    handler = OnPermissionStatusNotificationHandler(user_query, dispatcher)
    record = _make_record(
        "permission_request.submitted.v1",
        {
            "request_id": 43,
            "user_id": 10,
            "category": "ABSENCE",
            "note": "Bị ốm",
        },
    )

    await handler.handle(record)

    dispatcher.dispatch.assert_awaited_once()
    dispatcher.dispatch_room.assert_not_awaited()


@pytest.mark.asyncio
async def test_approved_event_only_notifies_user_not_room(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "DISCORD_PERMISSION_ROOM_ID", "999888777")
    user_query = _mock_user_query()
    dispatcher = MagicMock()
    dispatcher.dispatch = AsyncMock(return_value={})
    dispatcher.dispatch_room = AsyncMock()

    handler = OnPermissionStatusNotificationHandler(user_query, dispatcher)
    record = _make_record(
        "permission_request.approved.v1",
        {
            "request_id": 44,
            "user_id": 10,
            "category": "ABSENCE",
            "meeting_id": 1,
            "old_meeting_id": None,
            "homework_id": None,
            "start_time": None,
            "decided_by": 1,
            "note": "Bị ốm",
        },
    )

    await handler.handle(record)

    dispatcher.dispatch.assert_awaited_once()
    dispatcher.dispatch_room.assert_not_awaited()


@pytest.mark.asyncio
async def test_async_dispatcher_dispatch_room_isolates_errors() -> None:
    in_app_store = MagicMock()
    discord_channel = MagicMock()
    discord_channel.channel_type = ChannelType.DISCORD
    discord_channel.send_room = AsyncMock(side_effect=RuntimeError("Discord 500"))

    dispatcher = AsyncNotificationDispatcher(
        in_app_store=in_app_store,
        channels=[discord_channel],
    )
    payload = NotificationPayload(
        user_id=10,
        title="Test",
        content="Body",
        category=NotificationCategory.PERMISSION_REQUEST,
    )

    result = await dispatcher.dispatch_room("999888777", payload)

    assert result.channel == ChannelType.DISCORD
    assert result.success is False
    assert result.status == "FAILED"
    assert "Discord 500" in (result.error_message or "")
