"""ListMyNotificationsQueryHandler — paginated current-user feed."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.application.dtos import NotificationDto, to_notification_dto
from app.reminder.domain.entity import NotificationCategory
from app.reminder.domain.repository import NotificationRepositoryPort


class ListMyNotificationsQueryHandler:
    def __init__(self, repository: NotificationRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        actor: AuthPrincipal,
        *,
        category: NotificationCategory | None = None,
        is_read: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[NotificationDto], int]:
        entities, total = await self._repository.get_user_notifications(
            actor.user_id,
            category=category,
            is_read=is_read,
            page=page,
            page_size=page_size,
        )
        return [to_notification_dto(entity) for entity in entities], total


__all__ = ["ListMyNotificationsQueryHandler"]
