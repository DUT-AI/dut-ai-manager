"""UnregisterPushSubscriptionCommandHandler — deactivate a push endpoint."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.application.dtos import UnregisterPushSubscriptionRequestDto
from app.reminder.domain.repository import PushSubscriptionRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class UnregisterPushSubscriptionCommandHandler:
    def __init__(
        self,
        repository: PushSubscriptionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self,
        data: UnregisterPushSubscriptionRequestDto,
        actor: AuthPrincipal,
    ) -> bool:
        async with self._uow:
            deactivated = await self._repository.deactivate_endpoint(
                data.endpoint
            )
            await self._uow.commit()
            return deactivated


__all__ = ["UnregisterPushSubscriptionCommandHandler"]
