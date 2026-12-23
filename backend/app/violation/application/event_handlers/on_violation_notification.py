"""Outbox consumer: notify users about violation ledger changes."""

from __future__ import annotations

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
from app.violation.application.event_handlers.recipient import build_recipient
from app.violation.contracts import ViolationChargedEvent, ViolationWaivedEvent


class OnViolationNotificationHandler:
    """Dispatch plain-text notifications for charged/waived ledger entries."""

    def __init__(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> None:
        self._user_query = user_query
        self._dispatcher = dispatcher

    async def handle(self, record: OutboxEventRecord) -> None:
        match record.event_type:
            case "violation.charged.v1":
                event = ViolationChargedEvent.model_validate(record.payload)
                await self._notify(
                    event.user_id,
                    title="⚠️ THÔNG BÁO VI PHẠM MỚI",
                    content=(
                        f"Bạn vừa bị ghi nhận một vi phạm mới. "
                        f"Lý do: {event.reason}. Mã bút toán #{event.entry_id}."
                    ),
                    level=NotificationLevel.CRITICAL,
                )
            case "violation.waived.v1":
                event = ViolationWaivedEvent.model_validate(record.payload)
                await self._notify(
                    event.user_id,
                    title="✅ THÔNG BÁO GỠ PHẠT VI PHẠM",
                    content=(
                        f"Một vi phạm của bạn đã được gỡ phạt. "
                        f"Lý do: {event.reason}. "
                        f"Mã bút toán gỡ phạt #{event.waiver_entry_id}."
                    ),
                    level=NotificationLevel.SUCCESS,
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
    ) -> None:
        recipient = await build_recipient(self._user_query, user_id)
        if recipient is None:
            return
        await self._dispatcher.dispatch(
            recipient,
            NotificationPayload(
                user_id=user_id,
                title=title,
                content=content,
                category=NotificationCategory.VIOLATION,
                level=level,
                action_url="/violations",
            ),
        )


__all__ = ["OnViolationNotificationHandler"]
