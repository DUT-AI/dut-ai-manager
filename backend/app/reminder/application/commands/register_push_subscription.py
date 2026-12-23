"""RegisterPushSubscriptionCommandHandler — register/re-activate Web Push."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.reminder.application.dtos import (
    PushSubscriptionRequestDto,
    PushSubscriptionResponseDto,
)
from app.reminder.domain.repository import PushSubscriptionRepositoryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class RegisterPushSubscriptionCommandHandler:
    def __init__(
        self,
        repository: PushSubscriptionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self,
        data: PushSubscriptionRequestDto,
        actor: AuthPrincipal,
    ) -> PushSubscriptionResponseDto:
        async with self._uow:
            subscription = await self._repository.save_or_update(
                actor.user_id,
                data.endpoint,
                data.keys.p256dh,
                data.keys.auth,
                data.user_agent,
            )
            await self._uow.commit()
        return PushSubscriptionResponseDto(
            subscription_id=subscription.id or 0,
            is_active=subscription.is_active,
        )


__all__ = ["RegisterPushSubscriptionCommandHandler"]
