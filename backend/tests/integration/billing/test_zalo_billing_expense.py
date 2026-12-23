"""US1: Zalo bind/messaging, billing SePay idempotency and expense totals."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from worker_app.container import build_container

from app.billing.application.commands import (
    GenerateViolationInvoicesCommandHandler,
    ProcessSePayWebhookCommandHandler,
)
from app.billing.contracts import BillingQueryPort
from app.billing.infrastructure.model import InvoiceModel
from app.billing.schemas import MonthlyInvoiceCreate, SePayWebhookPayload
from app.core.config import settings
from app.core.principal import AuthPrincipal, PrincipalType
from app.expense.application.commands import (
    CreateExpenseCommandHandler,
    UpdateExpenseStatusCommandHandler,
)
from app.expense.contracts import ExpenseQueryPort
from app.expense.domain.entity import ExpenseStatus
from app.expense.schemas import (
    ExpenseInvoiceCreate,
    ExpenseInvoiceStatusUpdate,
)
from app.reminder.infrastructure.model import NotificationModel
from app.shared.domain.exceptions import ForbiddenError
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.user.contracts import UserQueryPort
from app.user.infrastructure.model import UserModel
from app.violation.application.commands import CreateViolationChargeCommandHandler
from app.violation.application.dtos import ViolationChargeCreate
from app.violation.application.period import stats_period
from app.zalo.application.commands import (
    GenerateBotBindCodeCommandHandler,
    HandleBotWebhookCommandHandler,
)
from app.zalo.contracts import ZaloMessagingPort
from app.zalo.infrastructure.zalo_bot_client import ZaloBotClient
from app.zalo.schemas import (
    ZaloBotChatPayload,
    ZaloBotMessagePayload,
    ZaloBotWebhookPayload,
)
from tests.integration.helpers import (
    drain_outbox,
    seed_team,
    seed_user,
)

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _admin_actor(admin_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=admin_id,
        actor_type=PrincipalType.USER,
        name="Phase6 Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def _user_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"User {user_id}",
    )


def test_zalo_bind_code_and_messaging_port(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    user_id = seed_user(sync_session_factory, name="Zalo User")
    sent_messages: list[tuple[str, str]] = []

    async def fake_send_message(
        self, chat_id: str, text: str
    ) -> dict[str, object] | None:
        sent_messages.append((chat_id, text))
        return {"ok": True}

    monkeypatch.setattr(ZaloBotClient, "send_message", fake_send_message)

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                generate = await scope.get(GenerateBotBindCodeCommandHandler)
                bind_code = await generate.execute(_user_actor(user_id))
                webhook = await scope.get(HandleBotWebhookCommandHandler)
                result = await webhook.execute(
                    ZaloBotWebhookPayload(
                        event_name="user_send_text",
                        message=ZaloBotMessagePayload(
                            text=bind_code.bind_code,
                            chat=ZaloBotChatPayload(id="bot-chat-1"),
                        ),
                    )
                )
                query = await scope.get(UserQueryPort)
                contact = await query.get_contact(user_id)
                messaging = await scope.get(ZaloMessagingPort)
                delivery = await messaging.send_plain_text_to_user(
                    user_id, "Thông báo Zalo", "Nội dung thông báo"
                )
            return bind_code, result, contact, delivery
        finally:
            await container.close()

    bind_code, result, contact, delivery = asyncio.run(_run())

    assert len(bind_code.bind_code) == 6
    assert result["status"] == "success"
    assert contact is not None
    assert contact.zalo_bot_id == "bot-chat-1"
    assert delivery.delivered is True
    assert delivery.user_id == user_id
    assert any(chat_id == "bot-chat-1" for chat_id, _text in sent_messages)

    with sync_session_factory() as session:
        user = session.get(UserModel, user_id)
        assert user is not None
        assert user.zalo_bot_id == "bot-chat-1"
        assert user.zalo_bind_code is None


def test_billing_violation_invoice_and_sepay_idempotency(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Billing User")
    admin_id = seed_user(sync_session_factory, name="Billing Admin")
    now = datetime.now(UTC)
    year, month = stats_period(now)
    auth_token = settings.SEPAY_WEBHOOK_SECRET or None

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                create_violation = await scope.get(
                    CreateViolationChargeCommandHandler
                )
                charges = await create_violation.execute(
                    ViolationChargeCreate(
                        user_ids=[user_id],
                        reason="Vi phạm tháng",
                        occurred_at=now,
                    ),
                    _admin_actor(admin_id),
                )
                generate = await scope.get(
                    GenerateViolationInvoicesCommandHandler
                )
                generated = await generate.execute(
                    MonthlyInvoiceCreate(
                        month=month,
                        year=year,
                        fund_code="DUT_AI",
                        user_ids=[user_id],
                        violation_price=20000,
                        fund_amount=50000,
                        execute=True,
                    ),
                    _admin_actor(admin_id),
                )
                invoice = generated.invoices[0]
                webhook = await scope.get(ProcessSePayWebhookCommandHandler)
                payload = SePayWebhookPayload(
                    id=900001,
                    gateway="MBBank",
                    transactionDate="2026-12-19",
                    accountNumber="123456",
                    content=f"chuyen {invoice.reference_code}",
                    transferType="in",
                    transferAmount=invoice.amount,
                )
                first = await webhook.execute(payload, auth_token)
                second = await webhook.execute(payload, auth_token)
                billing_query = await scope.get(BillingQueryPort)
                summaries = await billing_query.list_invoices_for_actor(
                    _admin_actor(admin_id), user_id, month, year
                )
            return charges, generated, invoice, first, second, summaries
        finally:
            await container.close()

    charges, generated, invoice, first, second, summaries = asyncio.run(_run())

    assert len(charges) == 1
    assert len(generated.invoices) == 1
    assert generated.invoices[0].amount == 70000
    assert generated.invoices[0].status.value == "PENDING"
    assert len(generated.invoices[0].items) == 2
    assert first is True
    assert second is True
    assert len(summaries) == 1
    assert summaries[0].status == "PAID"

    with sync_session_factory() as session:
        invoice_row = session.get(InvoiceModel, invoice.id)
        assert invoice_row is not None
        assert invoice_row.status == "PAID"
        assert invoice_row.transaction_id == "900001"
        paid_events = int(
            session.scalar(
                select(func.count())
                .select_from(OutboxEventModel)
                .where(OutboxEventModel.event_type == "billing.invoice_paid.v1")
            )
            or 0
        )
        created_events = int(
            session.scalar(
                select(func.count())
                .select_from(OutboxEventModel)
                .where(
                    OutboxEventModel.event_type
                    == "billing.invoice_created.v1"
                )
            )
            or 0
        )
    assert paid_events == 1
    assert created_events == 1

    drain_outbox()
    with sync_session_factory() as session:
        paid_notifications = int(
            session.scalar(
                select(func.count())
                .select_from(NotificationModel)
                .where(
                    NotificationModel.user_id == user_id,
                    NotificationModel.title == "✅ THANH TOÁN THÀNH CÔNG",
                )
            )
            or 0
        )
        created_notifications = int(
            session.scalar(
                select(func.count())
                .select_from(NotificationModel)
                .where(
                    NotificationModel.user_id == user_id,
                    NotificationModel.title == "💰 HÓA ĐƠN MỚI CẦN THANH TOÁN",
                )
            )
            or 0
        )
    assert paid_notifications == 1
    assert created_notifications == 1


def test_expense_create_approve_and_total_query(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Expense User")
    admin_id = seed_user(sync_session_factory, name="Expense Admin")
    team_id = seed_team(
        sync_session_factory, name="Expense Team", member_ids=(user_id,)
    )
    now_vn = datetime.now(UTC).astimezone(_VN_TZ)
    expense_date = now_vn.date()
    month = expense_date.month
    year = expense_date.year

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                create = await scope.get(CreateExpenseCommandHandler)
                expense = await create.execute(
                    ExpenseInvoiceCreate(
                        expense_date=expense_date,
                        amount=120000,
                        description="Chi tiêu quỹ tháng",
                        spender_id=user_id,
                        fund_code="DUT_AI",
                        team_id=team_id,
                        status=ExpenseStatus.UNPAID,
                        note="Quỹ tháng",
                    ),
                    _admin_actor(admin_id),
                )
                update_status = await scope.get(
                    UpdateExpenseStatusCommandHandler
                )
                updated = await update_status.execute(
                    expense.id,
                    ExpenseInvoiceStatusUpdate(
                        status=ExpenseStatus.PAID,
                        payment_date=expense_date,
                    ),
                    _admin_actor(admin_id),
                )
                query = await scope.get(ExpenseQueryPort)
                total = await query.get_total_expenses(
                    _admin_actor(admin_id), month, year, "DUT_AI"
                )
                forbidden: ForbiddenError | None = None
                try:
                    await query.get_total_expenses(
                        _user_actor(user_id), month, year, "DUT_AI"
                    )
                except ForbiddenError as exc:
                    forbidden = exc
            return expense, updated, total, forbidden
        finally:
            await container.close()

    expense, updated, total, forbidden = asyncio.run(_run())

    assert expense.status == ExpenseStatus.UNPAID
    assert expense.amount == 120000
    assert updated.status == ExpenseStatus.PAID
    assert updated.payment_date == expense_date
    assert total == 120000
    assert isinstance(forbidden, ForbiddenError)
