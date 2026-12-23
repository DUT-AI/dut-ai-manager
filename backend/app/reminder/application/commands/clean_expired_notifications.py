"""CleanExpiredNotificationsCommandHandler — TTL housekeeping."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.reminder.domain.repository import NotificationRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CleanExpiredNotificationsCommandHandler:
    def __init__(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, retention_days: int = 30) -> int:
        cutoff = datetime.now(UTC) - timedelta(days=retention_days)
        async with self._uow:
            deleted = await self._repository.delete_read_before(cutoff)
            await self._uow.commit()
            return deleted


__all__ = ["CleanExpiredNotificationsCommandHandler"]
