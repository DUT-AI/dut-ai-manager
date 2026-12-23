"""Adapter implementing ``ZaloMessagingPort`` over user contacts and Zalo clients."""

from __future__ import annotations

from app.shared.domain.exceptions import DomainError
from app.user.contracts import UserQueryPort
from app.zalo.contracts import ZaloDeliveryResultDto, ZaloMessagingPort
from app.zalo.infrastructure.zalo_bot_client import ZaloBotClient
from app.zalo.infrastructure.zalo_client import ZaloClient


class ZaloMessagingAdapter(ZaloMessagingPort):
    """Send plain-text notifications through Zalo Bot or Official Account."""

    def __init__(
        self,
        user_query: UserQueryPort,
        zalo_client: ZaloClient,
        zalo_bot_client: ZaloBotClient,
    ) -> None:
        self._user_query = user_query
        self._zalo_client = zalo_client
        self._zalo_bot_client = zalo_bot_client

    async def send_plain_text_to_user(
        self, user_id: int, title: str, body: str
    ) -> ZaloDeliveryResultDto:
        contact = await self._user_query.get_contact(user_id)
        if contact is None:
            return ZaloDeliveryResultDto(
                user_id=user_id,
                delivered=False,
                error_message="Không tìm thấy người dùng",
            )
        plain_text = f"{title}\n\n{body}"
        try:
            if contact.zalo_bot_id:
                result = await self._zalo_bot_client.send_message(
                    chat_id=contact.zalo_bot_id, text=plain_text
                )
                if result is None:
                    return ZaloDeliveryResultDto(
                        user_id=user_id,
                        delivered=False,
                        error_message=(
                            "Zalo Bot chưa được cấu hình hoặc gửi tin thất bại"
                        ),
                    )
                return ZaloDeliveryResultDto(
                    user_id=user_id, delivered=True, error_message=None
                )
            if contact.zalo_id:
                result = await self._zalo_client.send_oa_message(
                    contact.zalo_id, plain_text
                )
                error = result.get("error")
                if error not in (None, 0, "0"):
                    return ZaloDeliveryResultDto(
                        user_id=user_id,
                        delivered=False,
                        error_message=str(error),
                    )
                return ZaloDeliveryResultDto(
                    user_id=user_id, delivered=True, error_message=None
                )
            return ZaloDeliveryResultDto(
                user_id=user_id,
                delivered=False,
                error_message="Người dùng chưa liên kết Zalo",
            )
        except DomainError as exc:
            return ZaloDeliveryResultDto(
                user_id=user_id,
                delivered=False,
                error_message=exc.message,
            )


__all__ = ["ZaloMessagingAdapter"]
