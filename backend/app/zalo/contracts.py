"""Public contract for the ``zalo`` module (Tier 8 — depends_on: ["user"])."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ZaloDeliveryResultDto(_FrozenDto):
    user_id: int
    delivered: bool
    error_message: str | None


class ZaloMessagingPort(Protocol):
    async def send_plain_text_to_user(
        self, user_id: int, title: str, body: str
    ) -> ZaloDeliveryResultDto: ...
