"""ListChatSessionsQueryHandler — list owned chat sessions."""

from __future__ import annotations

from app.chatbot.application.ports import ChatRepositoryPort
from app.chatbot.contracts import ChatSessionSummaryDto
from app.core.principal import AuthPrincipal


class ListChatSessionsQueryHandler:
    def __init__(self, repository: ChatRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, actor: AuthPrincipal
    ) -> list[ChatSessionSummaryDto]:
        sessions = await self._repository.get_user_sessions(actor.user_id)
        return [
            ChatSessionSummaryDto(
                id=session.id,
                user_id=session.user_id,
                title=session.title,
                created_at=session.created_at,
                updated_at=session.updated_at,
            )
            for session in sessions
        ]


__all__ = ["ListChatSessionsQueryHandler"]
