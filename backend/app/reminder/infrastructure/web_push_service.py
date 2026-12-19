"""Async Web Push service wrapping pywebpush via ``asyncio.to_thread``."""

from __future__ import annotations

import asyncio
import json

from loguru import logger
from pywebpush import WebPushException, webpush

from app.core.config import Settings
from app.reminder.domain.entity import PushSubscription
from app.reminder.domain.exceptions import (
    DeadTokenException,
    WebPushServiceException,
)


class WebPushService:
    """Send Web Push notifications using VAPID credentials."""

    def __init__(self, settings: Settings) -> None:
        self.public_key = settings.VAPID_PUBLIC_KEY
        self.private_key = settings.VAPID_PRIVATE_KEY
        self.claims_sub = settings.VAPID_CLAIMS_SUB

    def get_public_key(self) -> str:
        return self.public_key

    async def send_notification(
        self,
        subscription: PushSubscription,
        payload: dict[str, object],
        ttl: int = 86400,
        request_timeout: int = 5,
    ) -> bool:
        if not self.private_key:
            logger.warning(
                "VAPID_PRIVATE_KEY chưa được cấu hình, bỏ qua gửi Web Push."
            )
            return False
        subscription_info = {
            "endpoint": subscription.endpoint,
            "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
        }
        data_str = json.dumps(payload, ensure_ascii=False)
        vapid_claims: dict[str, str | int] = {"sub": self.claims_sub}
        try:
            await asyncio.to_thread(
                webpush,
                subscription_info=subscription_info,
                data=data_str,
                vapid_private_key=self.private_key,
                vapid_claims=vapid_claims,
                ttl=ttl,
                timeout=request_timeout,
            )
            logger.info(
                f"Gửi Web Push thành công tới user={subscription.user_id}"
            )
            return True
        except WebPushException as ex:
            status_code = ex.status_code
            logger.warning(
                f"Lỗi gửi Web Push tới endpoint {subscription.endpoint[:40]}...: "
                f"status={status_code}, error={str(ex)}"
            )
            if status_code in (404, 410):
                raise DeadTokenException(
                    f"Token expired or device unsubscribed: status {status_code}"
                ) from ex
            raise WebPushServiceException(
                f"Web Push delivery failed: {str(ex)}"
            ) from ex
        except OSError as ex:
            logger.error(f"Lỗi mạng khi gửi Web Push: {str(ex)}")
            raise WebPushServiceException(
                f"Unexpected Web Push error: {str(ex)}"
            ) from ex


__all__ = [
    "DeadTokenException",
    "WebPushService",
    "WebPushServiceException",
]
