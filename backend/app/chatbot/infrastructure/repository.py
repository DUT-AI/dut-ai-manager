"""Async SQL repository for chat sessions and messages."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.chatbot.domain.entity import ChatMessage, ChatSession
from app.chatbot.infrastructure.models import ChatMessageModel, ChatSessionModel


class AsyncChatRepository:
    """Request-scoped async repository enforcing max 5 sessions per user."""

    MAX_SESSIONS_PER_USER = 5

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_sessions(self, user_id: int) -> list[ChatSession]:
        stmt = (
            select(ChatSessionModel)
            .where(ChatSessionModel.user_id == user_id)
            .order_by(ChatSessionModel.updated_at.desc())
            .limit(self.MAX_SESSIONS_PER_USER)
        )
        models = (await self.session.scalars(stmt)).all()
        return [model.to_entity(include_messages=False) for model in models]

    async def get_session_by_id(
        self,
        session_id: UUID,
        user_id: int,
        include_messages: bool = False,
    ) -> ChatSession | None:
        stmt = select(ChatSessionModel).where(
            ChatSessionModel.id == session_id,
            ChatSessionModel.user_id == user_id,
        )
        if include_messages:
            stmt = stmt.options(selectinload(ChatSessionModel.messages))
        model = (await self.session.scalars(stmt)).first()
        return (
            model.to_entity(include_messages=include_messages)
            if model is not None
            else None
        )

    async def create_session(self, session: ChatSession) -> ChatSession:
        existing_stmt = (
            select(ChatSessionModel)
            .where(ChatSessionModel.user_id == session.user_id)
            .order_by(ChatSessionModel.updated_at.asc())
        )
        existing_sessions = list((await self.session.scalars(existing_stmt)).all())
        if len(existing_sessions) >= self.MAX_SESSIONS_PER_USER:
            excess_count = len(existing_sessions) - self.MAX_SESSIONS_PER_USER + 1
            for old_model in existing_sessions[:excess_count]:
                await self.session.delete(old_model)
            await self.session.flush()
        model = ChatSessionModel.from_entity(session)
        self.session.add(model)
        await self.session.flush()
        return session

    async def update_session(self, session: ChatSession) -> ChatSession:
        model = await self.session.get(ChatSessionModel, session.id)
        if model is not None and model.user_id == session.user_id:
            model.title = session.title
            model.updated_at = datetime.now(UTC)
            await self.session.flush()
        return session

    async def delete_session(self, session_id: UUID, user_id: int) -> bool:
        stmt = select(ChatSessionModel).where(
            ChatSessionModel.id == session_id,
            ChatSessionModel.user_id == user_id,
        )
        model = (await self.session.scalars(stmt)).first()
        if model is None:
            return False
        await self.session.delete(model)
        await self.session.flush()
        return True

    async def add_message(self, message: ChatMessage) -> ChatMessage:
        model = ChatMessageModel.from_entity(message)
        self.session.add(model)
        session_model = await self.session.get(
            ChatSessionModel, message.session_id
        )
        if session_model is not None:
            session_model.updated_at = datetime.now(UTC)
        await self.session.flush()
        if model.id is not None:
            message.id = model.id
        return message

    async def get_session_messages(
        self, session_id: UUID, user_id: int
    ) -> list[ChatMessage]:
        owner_stmt = select(ChatSessionModel.id).where(
            ChatSessionModel.id == session_id,
            ChatSessionModel.user_id == user_id,
        )
        if (await self.session.scalars(owner_stmt)).first() is None:
            return []
        stmt = (
            select(ChatMessageModel)
            .where(ChatMessageModel.session_id == session_id)
            .order_by(ChatMessageModel.created_at.asc())
        )
        models = (await self.session.scalars(stmt)).all()
        return [model.to_entity() for model in models]


__all__ = ["AsyncChatRepository"]
