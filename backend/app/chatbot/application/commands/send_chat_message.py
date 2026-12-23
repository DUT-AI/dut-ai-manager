"""SendChatMessageCommandHandler — Thin Orchestrator over Agent."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from uuid import UUID

from app.chatbot.application.ports import ChatRepositoryPort
from app.chatbot.domain.agent import Agent
from app.chatbot.domain.entity import ChatMessage, ChatSession
from app.chatbot.domain.value_objects import (
    AgentCompletionPayload,
    MessageRole,
)
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class SendChatMessageCommandHandler:
    """Orchestrates session persistence, Agent streaming and SSE output."""

    def __init__(
        self,
        repository: ChatRepositoryPort,
        uow: AsyncUnitOfWork,
        agent: Agent,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._agent = agent

    async def execute(
        self,
        message: str,
        session_id: UUID | None,
        actor: AuthPrincipal,
    ) -> AsyncGenerator[str, None]:
        user_id = actor.user_id
        is_new = False
        if session_id is not None:
            session = await self._repository.get_session_by_id(
                session_id, user_id
            )
            if session is None:
                raise EntityNotFoundError(
                    "Phiên trò chuyện không tồn tại hoặc không thuộc quyền sở hữu",
                    details={"session_id": str(session_id)},
                )
        else:
            session = ChatSession(user_id=user_id)
            session.update_title_from_first_message(message)
            async with self._uow:
                await self._repository.create_session(session)
                await self._uow.commit()
            is_new = True

        if is_new:
            payload = {
                "type": "session_created",
                "data": {"id": str(session.id), "title": session.title},
            }
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        user_message = ChatMessage(
            session_id=session.id,
            role=MessageRole.USER,
            content=message,
        )
        async with self._uow:
            await self._repository.add_message(user_message)
            await self._uow.commit()

        history = await self._repository.get_session_messages(
            session.id, user_id
        )
        completion_data: AgentCompletionPayload | None = None
        async for event in self._agent.run_stream(history[-8:], actor):
            if event.event_type == "complete":
                if isinstance(event.data, AgentCompletionPayload):
                    completion_data = event.data
                continue
            if event.event_type == "usage":
                continue
            payload = {"type": event.event_type, "data": event.data}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        if completion_data is not None:
            assistant_message = ChatMessage(
                session_id=session.id,
                role=MessageRole.ASSISTANT,
                content=completion_data.content,
                metadata_info=completion_data.metadata,
            )
            async with self._uow:
                await self._repository.add_message(assistant_message)
                await self._uow.commit()
            done_payload = {"type": "done", "data": completion_data.content}
            yield f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"

        yield "data: [DONE]\n\n"


__all__ = ["SendChatMessageCommandHandler"]
