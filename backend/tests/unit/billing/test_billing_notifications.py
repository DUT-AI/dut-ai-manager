"""Unit tests for the billing invoice notification outbox consumer.

``app.billing.application.notification_handler.BillingNotificationHandler`` was
retired with the Phase 2 outbox cutover (in-process EventBus removed). The
modern consumer is
``app.billing.application.event_handlers.on_invoice_notification.OnInvoiceNotificationHandler``,
which receives an ``OutboxEventRecord`` and dispatches a plain
title/content/level/action_url payload through ``AsyncNotificationDispatcher``.
"""

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.billing.application.event_handlers.on_invoice_notification import (
    OnInvoiceNotificationHandler,
)
from app.billing.application.event_handlers.recipient import build_recipient
from app.billing.contracts import InvoiceCreatedEvent, InvoicePaidEvent
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
)
from app.shared.infrastructure.outbox_model import build_outbox_record
from app.user.contracts import UserContactDto, UserSummaryDto

USER_ID = 10


def _summary() -> UserSummaryDto:
    return UserSummaryDto(
        id=USER_ID,
        name="Đỗ Hữu Minh Trí",
        email="tri@example.com",
        avatar_url=None,
        timezone="Asia/Ho_Chi_Minh",
        is_active=True,
    )


def _contact() -> UserContactDto:
    return UserContactDto(
        id=USER_ID,
        name="Đỗ Hữu Minh Trí",
        email="tri@example.com",
        discord_id="discord-1",
        zalo_id=None,
        zalo_bot_id="zalo-1",
        timezone="Asia/Ho_Chi_Minh",
        is_active=True,
    )


def _user_query(summary: UserSummaryDto | None = None) -> MagicMock:
    user_query = MagicMock()
    user_query.get_summary = AsyncMock(
        return_value=summary if summary is not None else _summary()
    )
    user_query.get_contact = AsyncMock(return_value=_contact())
    return user_query


def _handler(
    user_query: MagicMock | None = None,
    *,
    duplicate: bool = False,
) -> tuple[OnInvoiceNotificationHandler, MagicMock, MagicMock]:
    query = user_query if user_query is not None else _user_query()
    dispatcher = MagicMock()
    dispatcher.dispatch = AsyncMock()
    dedup = MagicMock()
    dedup.exists = AsyncMock(return_value=duplicate)
    return OnInvoiceNotificationHandler(query, dispatcher, dedup), dispatcher, dedup


@pytest.mark.asyncio
async def test_on_invoice_notification_created_notifies_owner() -> None:
    """``billing.invoice_created`` produces a warning notification for the owner."""
    handler, dispatcher, dedup = _handler()
    event = InvoiceCreatedEvent(
        invoice_id=1,
        user_id=USER_ID,
        amount=50000,
        reference_code="DUT123456",
        billing_period=date(2026, 10, 1),
    )
    record = build_outbox_record(event, aggregate_type="billing", aggregate_id="1")
    assert record.event_type == "billing.invoice_created.v1"

    await handler.handle(record)

    dispatcher.dispatch.assert_awaited_once()
    recipient, payload = dispatcher.dispatch.await_args.args
    assert recipient.id == USER_ID
    assert recipient.email == "tri@example.com"
    assert recipient.discord_id == "discord-1"
    assert payload.user_id == USER_ID
    assert payload.category == NotificationCategory.BILLING
    assert payload.level == NotificationLevel.WARNING
    assert payload.action_url.endswith("/dashboard/invoices")
    assert "10/2026" in payload.content
    assert "DUT123456" in payload.content
    dedup.exists.assert_awaited_once()


@pytest.mark.asyncio
async def test_on_invoice_notification_paid_notifies_owner() -> None:
    """``billing.invoice_paid`` produces a success notification with the txn id."""
    handler, dispatcher, _ = _handler()
    event = InvoicePaidEvent(
        invoice_id=1,
        user_id=USER_ID,
        amount=50000,
        transaction_id="TX_999888",
    )
    record = build_outbox_record(event, aggregate_type="billing", aggregate_id="1")
    assert record.event_type == "billing.invoice_paid.v1"

    await handler.handle(record)

    dispatcher.dispatch.assert_awaited_once()
    _, payload = dispatcher.dispatch.await_args.args
    assert payload.user_id == USER_ID
    assert payload.category == NotificationCategory.BILLING
    assert payload.level == NotificationLevel.SUCCESS
    assert "TX_999888" in payload.content
    assert "50000" in payload.content


@pytest.mark.asyncio
async def test_on_invoice_notification_skips_duplicate() -> None:
    """The dedup port suppresses an identical notification."""
    handler, dispatcher, dedup = _handler(duplicate=True)
    event = InvoiceCreatedEvent(
        invoice_id=1,
        user_id=USER_ID,
        amount=50000,
        reference_code="DUT123456",
        billing_period=date(2026, 10, 1),
    )
    record = build_outbox_record(event, aggregate_type="billing", aggregate_id="1")

    await handler.handle(record)

    dedup.exists.assert_awaited_once()
    dispatcher.dispatch.assert_not_awaited()


@pytest.mark.asyncio
async def test_on_invoice_notification_ignores_unknown_event_type() -> None:
    """Unrelated outbox rows must not raise inside the consumer loop."""
    handler, dispatcher, _ = _handler()
    record = build_outbox_record(
        InvoiceCreatedEvent(
            invoice_id=1,
            user_id=USER_ID,
            amount=50000,
            reference_code="DUT123456",
            billing_period=date(2026, 10, 1),
        ),
        aggregate_type="billing",
        aggregate_id="1",
    ).model_copy(update={"event_type": "billing.something_else.v1"})

    await handler.handle(record)

    dispatcher.dispatch.assert_not_awaited()


@pytest.mark.asyncio
async def test_on_invoice_notification_skips_unknown_recipient() -> None:
    """No dispatch happens when the user cannot be resolved at all."""
    user_query = _user_query(summary=None)
    user_query.get_summary = AsyncMock(return_value=None)
    user_query.get_contact = AsyncMock(return_value=None)
    handler, dispatcher, _ = _handler(user_query)
    record = build_outbox_record(
        InvoicePaidEvent(
            invoice_id=1,
            user_id=USER_ID,
            amount=50000,
            transaction_id="TX_999888",
        ),
        aggregate_type="billing",
        aggregate_id="1",
    )

    await handler.handle(record)

    dispatcher.dispatch.assert_not_awaited()


@pytest.mark.asyncio
async def test_build_recipient_merges_summary_and_contact() -> None:
    """``build_recipient`` keeps avatar from summary plus channel ids from contact."""
    recipient = await build_recipient(_user_query(), USER_ID)

    assert recipient is not None
    assert recipient.id == USER_ID
    assert recipient.name == "Đỗ Hữu Minh Trí"
    assert recipient.email == "tri@example.com"
    assert recipient.discord_id == "discord-1"
    assert recipient.zalo_bot_id == "zalo-1"


@pytest.mark.asyncio
async def test_build_recipient_falls_back_to_contact() -> None:
    """A missing summary still yields a recipient when the contact exists."""
    user_query = _user_query()
    user_query.get_summary = AsyncMock(return_value=None)

    recipient = await build_recipient(user_query, USER_ID)

    assert recipient is not None
    assert recipient.id == USER_ID
    assert recipient.name == "Đỗ Hữu Minh Trí"
    assert recipient.avatar_url is None

    missing = _user_query()
    missing.get_summary = AsyncMock(return_value=None)
    missing.get_contact = AsyncMock(return_value=None)
    assert await build_recipient(missing, USER_ID + 1) is None
