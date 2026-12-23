"""MarkAllNotificationsReadCommandHandler — mark all user notifications read."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.domain.repository import NotificationRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class MarkAllNotificationsReadCommandHandler:
    def __init__(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, actor: AuthPrincipal) -> int:
        async with self._uow:
            count = await self._repository.mark_all_as_read(actor.user_id)
            await self._uow.commit()
            return count


__all__ = ["MarkAllNotificationsReadCommandHandler"]
