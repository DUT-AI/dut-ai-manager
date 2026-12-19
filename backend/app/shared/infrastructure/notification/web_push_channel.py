"""Web Push notification channel adapter using Phase 6 async reminder APIs."""

from __future__ import annotations

from loguru import logger

from app.reminder.application.ports import WebPushPort
from app.reminder.domain.exceptions import (
    DeadTokenException,
    WebPushServiceException,
)
from app.reminder.domain.repository import PushSubscriptionRepositoryPort
from app.shared.infrastructure.notification.channel import (
    ChannelDeliveryResult,
    ChannelType,
    NotificationChannel,
)
from app.shared.infrastructure.notification.recipient import (
    NotificationRecipient,
)
from app.shared.infrastructure.notification_payload import NotificationPayload


class WebPushNotificationChannel(NotificationChannel):
    """Send Web Push notifications to active PWA subscriptions."""

    def __init__(
        self,
        repository: PushSubscriptionRepositoryPort,
        web_push: WebPushPort,
    ) -> None:
        self.repository = repository
        self.web_push = web_push

    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.WEB_PUSH

    async def send(
        self, user: NotificationRecipient, payload: NotificationPayload
    ) -> ChannelDeliveryResult:
        if user.id is None:
            return ChannelDeliveryResult(
                channel=ChannelType.WEB_PUSH,
                success=False,
                status="FAILED",
                error_message="Người dùng chưa có ID",
            )
        subscriptions = await self.repository.get_active_by_user_id(user.id)
        if not subscriptions:
            return ChannelDeliveryResult(
                channel=ChannelType.WEB_PUSH,
                success=False,
                status="NO_SUBSCRIPTION",
            )
        tag = (
            f"{payload.category.value}-{payload.task_id}"
            if payload.task_id
            else f"{payload.category.value}-notif"
        )
        payload_data: dict[str, object] = {
            "title": payload.title,
            "body": payload.content,
            "icon": "/icons/icon-192x192.png",
            "badge": "/icons/icon-192x192.png",
            "tag": tag,
            "data": {
                "url": payload.action_url or "/dashboard/notifications",
                "category": payload.category.value,
            },
        }
        sent_count = 0
        failed_count = 0
        for subscription in subscriptions:
            try:
                success = await self.web_push.send_notification(
                    subscription, payload_data
                )
                if success:
                    sent_count += 1
                    if subscription.id is not None:
                        await self.repository.update_last_used(
                            subscription.id
                        )
                else:
                    failed_count += 1
            except DeadTokenException:
                logger.info(
                    f"Phát hiện dead token cho user {user.id}, "
                    f"vô hiệu hóa endpoint: {subscription.endpoint[:40]}..."
                )
                await self.repository.deactivate_endpoint(
                    subscription.endpoint
                )
                failed_count += 1
            except (WebPushServiceException, OSError) as exc:
                logger.warning(
                    f"Lỗi gửi Web Push tới endpoint "
                    f"{subscription.endpoint[:40]}...: {exc}"
                )
                failed_count += 1
        if sent_count > 0:
            logger.info(
                f"WebPushNotificationChannel: Sent push to {sent_count} "
                f"device(s) for user {user.id}"
            )
            return ChannelDeliveryResult(
                channel=ChannelType.WEB_PUSH,
                success=True,
                status="SENT",
            )
        if failed_count > 0:
            return ChannelDeliveryResult(
                channel=ChannelType.WEB_PUSH,
                success=False,
                status="FAILED",
                error_message=f"All {failed_count} device push attempts failed",
            )
        return ChannelDeliveryResult(
            channel=ChannelType.WEB_PUSH,
            success=False,
            status="NO_SUBSCRIPTION",
        )


__all__ = ["WebPushNotificationChannel"]
