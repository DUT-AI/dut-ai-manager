"""Outbox consumer: notify users about created/paid invoices."""

from __future__ import annotations

from app.billing.application.event_handlers.recipient import build_recipient
from app.billing.application.ports import NotificationDedupPort
from app.billing.contracts import InvoiceCreatedEvent, InvoicePaidEvent
from app.core.config import settings
from app.shared.domain.outbox import OutboxEventRecord
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)
from app.user.contracts import UserQueryPort


class OnInvoiceNotificationHandler:
    def __init__(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> None:
        self._user_query = user_query
        self._dispatcher = dispatcher
        self._dedup = dedup

    async def handle(self, record: OutboxEventRecord) -> None:
        match record.event_type:
            case "billing.invoice_created.v1":
                event = InvoiceCreatedEvent.model_validate(record.payload)
                period_str = event.billing_period.strftime("%m/%Y")
                title = "💰 HÓA ĐƠN MỚI CẦN THANH TOÁN"
                content = (
                    f"Bạn có 01 hóa đơn mới kỳ tháng {period_str} cần thanh toán.\n"
                    f"Mã thanh toán: {event.reference_code}."
                )
                action_url = (
                    f"{settings.FRONTEND_URL.rstrip('/')}/dashboard/invoices"
                )
                await self._notify(
                    event.user_id,
                    title=title,
                    content=content,
                    level=NotificationLevel.WARNING,
                    action_url=action_url,
                )
            case "billing.invoice_paid.v1":
                event = InvoicePaidEvent.model_validate(record.payload)
                title = "✅ THANH TOÁN THÀNH CÔNG"
                content = (
                    f"Hệ thống đã nhận khoản thanh toán {event.amount} VNĐ của bạn.\n"
                    f"Mã hóa đơn #{event.invoice_id}. "
                    f"Mã giao dịch: {event.transaction_id}."
                )
                await self._notify(
                    event.user_id,
                    title=title,
                    content=content,
                    level=NotificationLevel.SUCCESS,
                    action_url="/dashboard/invoices",
                )
            case _:
                return

    async def _notify(
        self,
        user_id: int,
        *,
        title: str,
        content: str,
        level: NotificationLevel,
        action_url: str,
    ) -> None:
        recipient = await build_recipient(self._user_query, user_id)
        if recipient is None:
            return
        if await self._dedup.exists(
            user_id=user_id, title=title, content=content
        ):
            return
        await self._dispatcher.dispatch(
            recipient,
            NotificationPayload(
                user_id=user_id,
                title=title,
                content=content,
                category=NotificationCategory.BILLING,
                level=level,
                action_url=action_url,
            ),
        )


__all__ = ["OnInvoiceNotificationHandler"]
