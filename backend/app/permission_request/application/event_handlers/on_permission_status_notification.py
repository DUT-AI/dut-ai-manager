"""Outbox consumer: notify users about permission request status changes."""

from __future__ import annotations

from app.permission_request.application.event_handlers.recipient import (
    build_recipient,
)
from app.permission_request.contracts import (
    PermissionRequestApprovedEvent,
    PermissionRequestCancelledEvent,
    PermissionRequestRejectedEvent,
    PermissionRequestSubmittedEvent,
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


class OnPermissionStatusNotificationHandler:
    """Dispatch plain-text notifications for submitted/approved/rejected/cancelled."""

    def __init__(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> None:
        self._user_query = user_query
        self._dispatcher = dispatcher

    async def handle(self, record: OutboxEventRecord) -> None:
        match record.event_type:
            case "permission_request.submitted.v1":
                event = PermissionRequestSubmittedEvent.model_validate(
                    record.payload
                )
                await self._notify(
                    event.user_id,
                    title="📋 ĐƠN XIN PHÉP MỚI",
                    content=(
                        f"Bạn vừa gửi đơn xin phép loại {event.category} "
                        f"(mã đơn #{event.request_id})."
                    ),
                    level=NotificationLevel.INFO,
                )
            case "permission_request.approved.v1":
                event = PermissionRequestApprovedEvent.model_validate(
                    record.payload
                )
                await self._notify(
                    event.user_id,
                    title="✅ ĐƠN XIN PHÉP ĐÃ ĐƯỢC DUYỆT",
                    content=(
                        f"Đơn xin phép #{event.request_id} loại {event.category} "
                        "đã được duyệt."
                    ),
                    level=NotificationLevel.SUCCESS,
                )
            case "permission_request.rejected.v1":
                event = PermissionRequestRejectedEvent.model_validate(
                    record.payload
                )
                await self._notify(
                    event.user_id,
                    title="❌ ĐƠN XIN PHÉP BỊ TỪ CHỐI",
                    content=(
                        f"Đơn xin phép #{event.request_id} loại {event.category} "
                        f"bị từ chối. Lý do: {event.decision_note}."
                    ),
                    level=NotificationLevel.WARNING,
                )
            case "permission_request.cancelled.v1":
                event = PermissionRequestCancelledEvent.model_validate(
                    record.payload
                )
                await self._notify(
                    event.user_id,
                    title="ℹ️ ĐƠN XIN PHÉP ĐÃ HỦY",
                    content=(
                        f"Đơn xin phép #{event.request_id} loại {event.category} "
                        f"đã được hủy. Lý do: {event.cancel_reason}."
                    ),
                    level=NotificationLevel.INFO,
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
                category=NotificationCategory.PERMISSION_REQUEST,
                level=level,
                action_url="/permissions",
            ),
        )


__all__ = ["OnPermissionStatusNotificationHandler"]
