"""HandleMiniAppWebhookCommandHandler — verify and acknowledge Zalo Mini App events."""

from __future__ import annotations

import hashlib
import secrets

from loguru import logger

from app.core.config import settings
from app.shared.domain.exceptions import AuthenticationRequiredError
from app.zalo.infrastructure.zalo_bot_client import ZaloBotClient


class HandleMiniAppWebhookCommandHandler:
    def __init__(self, bot_client: ZaloBotClient | None = None) -> None:
        self._bot_client = bot_client

    def verify_signature(
        self, data: dict[str, object], signature: str | None
    ) -> bool:
        if not signature:
            return True
        secret = (
            settings.ZALO_WEBHOOK_SECRET
            or settings.ZALO_OPEN_API_KEY
            or settings.ZALO_APP_SECRET
        )
        if not secret:
            logger.warning(
                "[Zalo Webhook] Chưa cấu hình secret, bỏ qua kiểm tra chữ ký"
            )
            return True
        sorted_keys = sorted(data.keys())
        content = "".join(
            str(data[key]) for key in sorted_keys if data[key] is not None
        )
        expected_signature = hashlib.sha256(
            (content + secret).encode("utf-8")
        ).hexdigest()
        return secrets.compare_digest(
            signature.strip().lower(), expected_signature.lower()
        )

    async def execute(
        self, headers: dict[str, str], body: dict[str, object]
    ) -> dict[str, object]:
        logger.info(f"🚀 [Zalo Mini App Webhook] Nhận payload: {body}")
        signature = headers.get("x-zevent-signature") or headers.get(
            "X-ZEvent-Signature"
        )
        if signature and not self.verify_signature(body, signature):
            logger.warning("[Zalo Mini App Webhook] Signature verification failed")
            raise AuthenticationRequiredError("Chữ ký webhook Zalo không hợp lệ")

        event_name = body.get("event") or body.get("event_name") or "unknown"
        app_id = body.get("appId") or body.get("app_id") or settings.ZALO_APP_ID
        if event_name == "versions.review.done":
            version_id = body.get("versionId")
            status = body.get("status")
            desc = body.get("description", "")
            logger.info(
                f"📢 [Zalo Mini App Review] Phiên bản {version_id} "
                f"(App {app_id}) hoàn tất xét duyệt: status={status}, desc={desc}"
            )
        elif event_name in (
            "user_follow_oa",
            "user_unfollow_oa",
            "user_submit_info",
        ):
            logger.info(f"📢 [Zalo Mini App Event] Sự kiện người dùng: {event_name}")
        return {
            "error": 0,
            "message": "Success",
            "data": {"event": str(event_name), "appId": str(app_id)},
        }


__all__ = ["HandleMiniAppWebhookCommandHandler"]
