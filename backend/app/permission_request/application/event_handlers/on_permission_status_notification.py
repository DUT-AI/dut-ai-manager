"""Outbox consumer: notify users and Discord room about permission request status changes."""

from __future__ import annotations

from typing import Any

from loguru import logger

from app.core.config import settings
from app.permission_request.application.event_handlers.recipient import (
    PermissionNotificationRecipient,
    build_recipient,
)
from app.permission_request.contracts import (
    PermissionRequestApprovedEvent,
    PermissionRequestCancelledEvent,
    PermissionRequestRejectedEvent,
    PermissionRequestSubmittedEvent,
)
from app.shared.domain.datetime_types import to_vietnam_time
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

_CATEGORY_LABELS: dict[str, str] = {
    "ABSENCE": "Vắng sinh hoạt",
    "POSTPONE": "Tạm hoãn bài tập",
    "LATE": "Xin đi trễ",
    "CHANGE_MEETING": "Đổi buổi sinh hoạt",
    "JOIN_MEETING": "Xin tham gia buổi sinh hoạt",
    "OTHER": "Khác",
}


class OnPermissionStatusNotificationHandler:
    """Dispatch notifications for submitted/approved/rejected/cancelled."""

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
                recipient = await self._notify(
                    event.user_id,
                    title="📋 ĐƠN XIN PHÉP MỚI",
                    content=(
                        f"Bạn vừa gửi đơn xin phép loại {event.category} "
                        f"(mã đơn #{event.request_id})."
                    ),
                    level=NotificationLevel.INFO,
                )
                await self._notify_permission_room(event, recipient)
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
    ) -> PermissionNotificationRecipient | None:
        recipient = await build_recipient(self._user_query, user_id)
        if recipient is None:
            return None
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
        return recipient

    async def _notify_permission_room(
        self,
        event: PermissionRequestSubmittedEvent,
        recipient: PermissionNotificationRecipient | None,
    ) -> None:
        room_id = settings.DISCORD_PERMISSION_ROOM_ID.strip()
        if not room_id:
            logger.warning("DISCORD_PERMISSION_ROOM_ID is not configured.")
            return

        category_text = _CATEGORY_LABELS.get(event.category, "Không xác định")
        requester_name = (
            recipient.name if recipient is not None else f"User #{event.user_id}"
        )

        fields: list[dict[str, Any]] = [
            {"name": "👤 Người yêu cầu", "value": requester_name, "inline": True},
        ]
        if event.start_time is not None:
            time_str = to_vietnam_time(event.start_time).strftime("%d/%m/%Y %H:%M")
            fields.append(
                {"name": "⏰ Thời gian/Hạn", "value": time_str, "inline": True}
            )
        fields.append(
            {
                "name": "📝 Lý do",
                "value": event.note or "Không có lý do cụ thể",
                "inline": False,
            }
        )

        room_payload = NotificationPayload(
            user_id=event.user_id,
            title=f"📋 ĐƠN XIN PHÉP MỚI: {category_text.upper()}",
            content=(
                f"Thành viên {requester_name} vừa nộp 01 đơn xin phép loại "
                f"{category_text} (mã đơn #{event.request_id})."
            ),
            category=NotificationCategory.PERMISSION_REQUEST,
            level=NotificationLevel.WARNING,
            image_asset="anh-nhac-em-meme-9.webp",
            action_url="/permissions",
            fields=fields,
        )

        await self._dispatcher.dispatch_room(
            room_id=room_id,
            payload=room_payload,
        )


__all__ = ["OnPermissionStatusNotificationHandler"]
