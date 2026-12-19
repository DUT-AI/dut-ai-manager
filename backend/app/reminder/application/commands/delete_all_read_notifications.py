"""DeleteAllReadNotificationsCommandHandler — delete all read notifications."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.domain.repository import NotificationRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteAllReadNotificationsCommandHandler:
    def __init__(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, actor: AuthPrincipal) -> int:
        async with self._uow:
            deleted = await self._repository.delete_read_by_user(
                actor.user_id
            )
            await self._uow.commit()
            return deleted


__all__ = ["DeleteAllReadNotificationsCommandHandler"]
