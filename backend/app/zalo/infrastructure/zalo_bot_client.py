"""Async Zalo Bot client wrapper."""

from __future__ import annotations

from typing import cast

import zalo_bot
from loguru import logger

from app.core.config import settings


class ZaloBotClient:
    """Async client for Zalo Bot Platform messaging."""

    def __init__(self) -> None:
        self.bot = None
        if settings.ZALO_BOT_TOKEN:
            try:
                self.bot = zalo_bot.Bot(token=settings.ZALO_BOT_TOKEN)
            except (RuntimeError, ValueError) as exc:
                logger.warning(f"Không thể khởi tạo Zalo Bot client: {exc}")

    async def send_message(
        self, chat_id: str, text: str
    ) -> dict[str, object] | None:
        if self.bot is None:
            logger.warning(
                f"Zalo Bot client chưa được cấu hình token, bỏ qua gửi tin tới {chat_id}"
            )
            return None
        try:
            async with self.bot:
                msg = await self.bot.send_message(chat_id, text)
                logger.debug(f"Đã gửi tin nhắn Zalo Bot tới {chat_id}")
                try:
                    payload = msg.to_dict()
                except AttributeError:
                    return {}
                if isinstance(payload, dict):
                    return cast(dict[str, object], payload)
                return {}
        except Exception as exc:
            logger.error(f"Lỗi khi gửi tin nhắn Zalo Bot: {exc}")
            return None


__all__ = ["ZaloBotClient"]
