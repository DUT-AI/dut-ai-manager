"""GetUnreadCountQueryHandler — count unread notifications for actor."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.application.dtos import UnreadCountDto
from app.reminder.domain.repository import NotificationRepositoryPort


class GetUnreadCountQueryHandler:
    def __init__(self, repository: NotificationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, actor: AuthPrincipal) -> UnreadCountDto:
        count = await self._repository.get_unread_count(actor.user_id)
        return UnreadCountDto(unread_count=count)


__all__ = ["GetUnreadCountQueryHandler"]
