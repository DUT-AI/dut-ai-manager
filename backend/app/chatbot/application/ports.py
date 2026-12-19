"""Internal application port implemented by ``chatbot`` infrastructure."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.chatbot.domain.entity import ChatMessage, ChatSession


class ChatRepositoryPort(Protocol):
    async def get_user_sessions(self, user_id: int) -> list[ChatSession]: ...

    async def get_session_by_id(
        self,
        session_id: UUID,
        user_id: int,
        include_messages: bool = False,
    ) -> ChatSession | None: ...

    async def create_session(self, session: ChatSession) -> ChatSession: ...

    async def update_session(self, session: ChatSession) -> ChatSession: ...

    async def delete_session(self, session_id: UUID, user_id: int) -> bool: ...

    async def add_message(self, message: ChatMessage) -> ChatMessage: ...

    async def get_session_messages(
        self, session_id: UUID, user_id: int
    ) -> list[ChatMessage]: ...


__all__ = ["ChatRepositoryPort"]
