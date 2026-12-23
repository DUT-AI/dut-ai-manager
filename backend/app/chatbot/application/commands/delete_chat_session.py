"""DeleteChatSessionCommandHandler — delete an owned chat session."""

from __future__ import annotations

from uuid import UUID

from app.chatbot.application.ports import ChatRepositoryPort
from app.core.principal import AuthPrincipal
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteChatSessionCommandHandler:
    def __init__(
        self,
        repository: ChatRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self, session_id: UUID, actor: AuthPrincipal
    ) -> bool:
        async with self._uow:
            deleted = await self._repository.delete_session(
                session_id, actor.user_id
            )
            await self._uow.commit()
            return deleted


__all__ = ["DeleteChatSessionCommandHandler"]
