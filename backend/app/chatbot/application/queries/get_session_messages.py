"""GetSessionMessagesQueryHandler — chronological messages of owned session."""

from __future__ import annotations

from uuid import UUID

from app.chatbot.application.ports import ChatRepositoryPort
from app.chatbot.schemas import ChatMessageDto
from app.core.principal import AuthPrincipal


class GetSessionMessagesQueryHandler:
    def __init__(self, repository: ChatRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, session_id: UUID, actor: AuthPrincipal
    ) -> list[ChatMessageDto]:
        messages = await self._repository.get_session_messages(
            session_id, actor.user_id
        )
        return [
            ChatMessageDto(
                id=message.id,
                session_id=message.session_id,
                role=message.role,
                content=message.content,
                metadata_info=message.metadata_info,
                created_at=message.created_at,
            )
            for message in messages
        ]


__all__ = ["GetSessionMessagesQueryHandler"]
