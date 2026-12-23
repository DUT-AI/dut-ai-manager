"""Outbox consumer: notify users about bonus ledger changes."""

from __future__ import annotations

from app.bonus_point.application.event_handlers.recipient import build_recipient
from app.bonus_point.contracts import (
    BonusPointAwardedEvent,
    BonusPointReversedEvent,
)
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


class OnBonusPointNotificationHandler:
    """Dispatch plain-text notifications for awarded/reversed ledger entries."""

    def __init__(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> None:
        self._user_query = user_query
        self._dispatcher = dispatcher

    async def handle(self, record: OutboxEventRecord) -> None:
        match record.event_type:
            case "bonus_point.awarded.v1":
                event = BonusPointAwardedEvent.model_validate(record.payload)
                await self._notify(
                    event.user_id,
                    title="🏆 THÔNG BÁO CỘNG ĐIỂM THÀNH TÍCH",
                    content=(
                        f"Bạn vừa được cộng {event.points} điểm hoạt động "
                        f"({event.activity_type}). Lý do: {event.reason}. "
                        f"Mã bút toán #{event.entry_id}."
                    ),
                    level=NotificationLevel.SUCCESS,
                )
            case "bonus_point.reversed.v1":
                event = BonusPointReversedEvent.model_validate(record.payload)
                await self._notify(
                    event.user_id,
                    title="ℹ️ THÔNG BÁO HOÀN TÁC ĐIỂM THƯỞNG",
                    content=(
                        f"Một bút toán điểm thưởng của bạn đã được hoàn tác "
                        f"({event.reversed_points} điểm). Lý do: {event.reason}. "
                        f"Mã bút toán hoàn tác #{event.reversal_entry_id}."
                    ),
                    level=NotificationLevel.WARNING,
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
                category=NotificationCategory.BONUS_POINT,
                level=level,
                action_url="/bonus-points",
            ),
        )


__all__ = ["OnBonusPointNotificationHandler"]
