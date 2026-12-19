"""
Unit tests for the Web Push command handlers (Phase 6 CQRS) and WebPushService.

Covers ``RegisterPushSubscriptionCommandHandler``,
``UnregisterPushSubscriptionCommandHandler``, ``SendWebPushCommandHandler`` and
the async ``WebPushService.send_notification`` timeout plumbing.
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pywebpush import WebPushException

from app.core.principal import AuthPrincipal, PrincipalType
from app.reminder.application.commands.register_push_subscription import (
    RegisterPushSubscriptionCommandHandler,
)
from app.reminder.application.commands.send_web_push import SendWebPushCommandHandler
from app.reminder.application.commands.unregister_push_subscription import (
    UnregisterPushSubscriptionCommandHandler,
)
from app.reminder.application.dtos import (
    PushSubscriptionKeysDto,
    PushSubscriptionRequestDto,
    UnregisterPushSubscriptionRequestDto,
)
from app.reminder.domain.entity import PushSubscription
from app.reminder.domain.exceptions import (
    DeadTokenException,
    WebPushServiceException,
)
from app.reminder.infrastructure.web_push_service import WebPushService
from tests.fixtures.async_uow import FakeAsyncUnitOfWork

SAMPLE_ENDPOINT = "https://fcm.googleapis.com/fcm/send/sample_endpoint_1"


def _actor(user_id: int = 10) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name="Push User",
    )


@pytest.fixture
def mock_push_repo():
    repo = MagicMock()
    repo.save_or_update = AsyncMock()
    repo.deactivate_endpoint = AsyncMock(return_value=True)
    repo.get_active_by_user_id = AsyncMock(return_value=[])
    repo.update_last_used = AsyncMock()
    return repo


@pytest.fixture
def mock_web_push_service():
    web_push = MagicMock()
    web_push.send_notification = AsyncMock(return_value=True)
    return web_push


@pytest.fixture
def sample_subscription():
    return PushSubscription(
        id=1,
        user_id=10,
        endpoint=SAMPLE_ENDPOINT,
        p256dh="test_p256dh_key",
        auth="test_auth_secret",
        user_agent="Chrome on Android",
        is_active=True,
        created_at=datetime(2026, 10, 21, 10, 0, 0),
    )


@pytest.mark.asyncio
async def test_register_push_subscription_success(
    mock_push_repo, sample_subscription, fake_uow: FakeAsyncUnitOfWork
) -> None:
    mock_push_repo.save_or_update.return_value = sample_subscription

    handler = RegisterPushSubscriptionCommandHandler(mock_push_repo, fake_uow)
    dto = PushSubscriptionRequestDto(
        endpoint=SAMPLE_ENDPOINT,
        keys=PushSubscriptionKeysDto(
            p256dh="test_p256dh_key",
            auth="test_auth_secret",
        ),
        user_agent="Chrome on Android",
    )

    result = await handler.execute(dto, _actor(user_id=10))

    assert result.subscription_id == 1
    assert result.is_active is True
    mock_push_repo.save_or_update.assert_awaited_once_with(
        10,
        SAMPLE_ENDPOINT,
        "test_p256dh_key",
        "test_auth_secret",
        "Chrome on Android",
    )
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_unregister_push_subscription_success(
    mock_push_repo, fake_uow: FakeAsyncUnitOfWork
) -> None:
    handler = UnregisterPushSubscriptionCommandHandler(mock_push_repo, fake_uow)
    dto = UnregisterPushSubscriptionRequestDto(endpoint=SAMPLE_ENDPOINT)

    result = await handler.execute(dto, _actor(user_id=10))

    assert result is True
    mock_push_repo.deactivate_endpoint.assert_awaited_once_with(SAMPLE_ENDPOINT)
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_send_web_push_success(
    mock_push_repo, sample_subscription, mock_web_push_service, fake_uow: FakeAsyncUnitOfWork
) -> None:
    mock_push_repo.get_active_by_user_id.return_value = [sample_subscription]

    handler = SendWebPushCommandHandler(mock_push_repo, fake_uow, mock_web_push_service)
    result = await handler.execute(
        _actor(user_id=10),
        title="Lịch họp Lab chiều nay",
        body="Họp lúc 14:00 tại phòng AI.",
        action_url="/dashboard/meetings/123",
    )

    assert result.sent_count == 1
    assert result.failed_count == 0
    mock_web_push_service.send_notification.assert_awaited_once()
    payload = mock_web_push_service.send_notification.await_args.args[1]
    assert payload["title"] == "Lịch họp Lab chiều nay"
    assert payload["data"]["url"] == "/dashboard/meetings/123"
    mock_push_repo.update_last_used.assert_awaited_once_with(1)
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_send_web_push_dead_token_auto_deactivate(
    mock_push_repo, sample_subscription, mock_web_push_service, fake_uow: FakeAsyncUnitOfWork
) -> None:
    mock_push_repo.get_active_by_user_id.return_value = [sample_subscription]
    mock_web_push_service.send_notification.side_effect = DeadTokenException(
        "Token 410 Gone"
    )

    handler = SendWebPushCommandHandler(mock_push_repo, fake_uow, mock_web_push_service)
    result = await handler.execute(
        _actor(user_id=10),
        title="Nhắc nhở bài tập",
        body="Hạn chót hôm nay",
    )

    assert result.sent_count == 0
    assert result.failed_count == 1
    mock_push_repo.deactivate_endpoint.assert_awaited_once_with(SAMPLE_ENDPOINT)
    mock_push_repo.update_last_used.assert_not_awaited()


@pytest.mark.asyncio
async def test_send_web_push_service_error_counts_failure(
    mock_push_repo, sample_subscription, mock_web_push_service, fake_uow: FakeAsyncUnitOfWork
) -> None:
    """Lỗi tạm thời (5xx/network) chỉ tính failed, không vô hiệu hóa endpoint."""
    mock_push_repo.get_active_by_user_id.return_value = [sample_subscription]
    mock_web_push_service.send_notification.side_effect = WebPushServiceException(
        "Web Push delivery failed: status 502"
    )

    handler = SendWebPushCommandHandler(mock_push_repo, fake_uow, mock_web_push_service)
    result = await handler.execute(_actor(user_id=10))

    assert result.sent_count == 0
    assert result.failed_count == 1
    mock_push_repo.deactivate_endpoint.assert_not_awaited()
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_send_web_push_no_subscriptions(
    mock_push_repo, mock_web_push_service, fake_uow: FakeAsyncUnitOfWork
) -> None:
    mock_push_repo.get_active_by_user_id.return_value = []

    handler = SendWebPushCommandHandler(mock_push_repo, fake_uow, mock_web_push_service)
    result = await handler.execute(_actor(user_id=99))

    assert result.sent_count == 0
    assert result.failed_count == 0
    mock_web_push_service.send_notification.assert_not_awaited()
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_web_push_service_passes_timeout(sample_subscription) -> None:
    """``send_notification`` chuyển ``request_timeout`` xuống pywebpush (async)."""
    mock_settings = MagicMock()
    mock_settings.VAPID_PUBLIC_KEY = "pub"
    mock_settings.VAPID_PRIVATE_KEY = "priv"
    mock_settings.VAPID_CLAIMS_SUB = "mailto:test@example.com"

    service = WebPushService(mock_settings)

    with patch("app.reminder.infrastructure.web_push_service.webpush") as mock_webpush:
        mock_webpush.return_value = MagicMock(status_code=201)
        result = await service.send_notification(
            sample_subscription, {"title": "Hi"}, request_timeout=5
        )

    assert result is True
    assert mock_webpush.call_args.kwargs["timeout"] == 5


@pytest.mark.asyncio
async def test_web_push_service_dead_token_raises_typed_exception(
    sample_subscription,
) -> None:
    """HTTP 410 từ pywebpush phải thành ``DeadTokenException``."""
    mock_settings = MagicMock()
    mock_settings.VAPID_PUBLIC_KEY = "pub"
    mock_settings.VAPID_PRIVATE_KEY = "priv"
    mock_settings.VAPID_CLAIMS_SUB = "mailto:test@example.com"
    service = WebPushService(mock_settings)

    with patch("app.reminder.infrastructure.web_push_service.webpush") as mock_webpush:
        failure = WebPushException("Gone", response=MagicMock(status_code=410))
        mock_webpush.side_effect = failure
        with pytest.raises(DeadTokenException):
            await service.send_notification(sample_subscription, {"title": "Hi"})

    assert mock_webpush.call_count == 1
