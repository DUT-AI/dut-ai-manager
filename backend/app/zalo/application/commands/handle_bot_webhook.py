"""HandleBotWebhookCommandHandler — bind a Zalo Bot chat by bind code."""

from __future__ import annotations

from loguru import logger

from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserZaloLinkPort
from app.zalo.infrastructure.zalo_bot_client import ZaloBotClient
from app.zalo.schemas import ZaloBotWebhookPayload


class HandleBotWebhookCommandHandler:
    def __init__(
        self,
        zalo_link_port: UserZaloLinkPort,
        bot_client: ZaloBotClient,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._zalo_link_port = zalo_link_port
        self._bot_client = bot_client
        self._uow = uow

    @staticmethod
    def _extract_sender_id(payload: ZaloBotWebhookPayload) -> str | None:
        message = payload.message
        if message is not None:
            if message.chat is not None and message.chat.id:
                return message.chat.id
            if message.sender is not None and message.sender.id:
                return message.sender.id
        if payload.sender is not None and payload.sender.id:
            return payload.sender.id
        return None

    @staticmethod
    def _extract_text(payload: ZaloBotWebhookPayload) -> str | None:
        if payload.message is not None and payload.message.text:
            return payload.message.text
        if payload.text:
            return payload.text
        return None

    async def execute(self, payload: ZaloBotWebhookPayload) -> dict[str, object]:
        logger.info(f"Nhận Zalo Bot webhook: {payload.event_name}")
        if payload.event_name not in ("user_send_text", "message.text.received"):
            return {"status": "received"}
        sender_id = self._extract_sender_id(payload)
        text = self._extract_text(payload)
        if sender_id and text:
            bind_code = text.strip().upper()
            summary = await self._zalo_link_port.bind_zalo_bot_by_code(
                bind_code, sender_id
            )
            if summary is not None:
                async with self._uow:
                    await self._uow.commit()
                await self._bot_client.send_message(
                    chat_id=sender_id,
                    text=(
                        f"✅ Liên kết thành công! Tài khoản {summary.name} "
                        "sẽ nhận thông báo tại đây."
                    ),
                )
                return {"status": "success", "message": "Bound successfully"}
            await self._bot_client.send_message(
                chat_id=sender_id,
                text="❌ Mã liên kết không hợp lệ hoặc đã hết hạn.",
            )
        return {"status": "received"}


__all__ = ["HandleBotWebhookCommandHandler"]
