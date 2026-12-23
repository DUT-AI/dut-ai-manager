"""MarkNotificationReadCommandHandler — mark one notification read."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.application.dtos import NotificationDto, to_notification_dto
from app.reminder.domain.repository import NotificationRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class MarkNotificationReadCommandHandler:
    def __init__(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self, notification_id: int, actor: AuthPrincipal
    ) -> NotificationDto | None:
        async with self._uow:
            entity = await self._repository.mark_as_read(
                notification_id, actor.user_id
            )
            await self._uow.commit()
        if entity is None:
            return None
        return to_notification_dto(entity)


__all__ = ["MarkNotificationReadCommandHandler"]
