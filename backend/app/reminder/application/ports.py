"""Application ports implemented by ``reminder`` infrastructure adapters."""

from __future__ import annotations

from typing import Protocol

from app.reminder.domain.entity import PushSubscription


class WebPushPort(Protocol):
    def get_public_key(self) -> str: ...

    async def send_notification(
        self,
        subscription: PushSubscription,
        payload: dict[str, object],
        ttl: int = 86400,
        request_timeout: int = 5,
    ) -> bool: ...


__all__ = ["WebPushPort"]
