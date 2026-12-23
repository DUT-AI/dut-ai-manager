"""Notification dedup adapter for billing outbox consumers."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.application.ports import NotificationDedupPort


class SqlNotificationDedupAdapter(NotificationDedupPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def exists(self, *, user_id: int, title: str, content: str) -> bool:
        count = await self._session.scalar(
            text(
                """
                SELECT COUNT(*) FROM notifications
                WHERE user_id = :user_id AND title = :title AND content = :content
                """
            ),
            {"user_id": user_id, "title": title, "content": content},
        )
        return bool(count and int(count) > 0)


__all__ = ["SqlNotificationDedupAdapter"]
