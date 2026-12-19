"""DeleteNotificationCommandHandler — hard-delete one owned notification."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.domain.repository import NotificationRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteNotificationCommandHandler:
    def __init__(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self, notification_id: int, actor: AuthPrincipal
    ) -> bool:
        async with self._uow:
            deleted = await self._repository.delete_by_id_and_user(
                notification_id, actor.user_id
            )
            await self._uow.commit()
            return deleted


__all__ = ["DeleteNotificationCommandHandler"]
