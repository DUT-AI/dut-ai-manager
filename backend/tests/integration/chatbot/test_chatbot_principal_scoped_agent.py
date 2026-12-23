"""US3: principal-scoped ReAct agent, persistence and ownership checks."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

from sqlalchemy import func, select
from worker_app.container import build_container

from app.chatbot.application.commands import (
    DeleteChatSessionCommandHandler,
    SendChatMessageCommandHandler,
)
from app.chatbot.application.queries import (
    GetQuickPromptsQueryHandler,
    GetSessionMessagesQueryHandler,
    ListChatSessionsQueryHandler,
)
from app.chatbot.domain.value_objects import MessageRole
from app.chatbot.infrastructure.llm_client import LLMClient
from app.chatbot.infrastructure.models import ChatMessageModel, ChatSessionModel
from app.core.principal import AuthPrincipal, PrincipalType
from tests.integration.helpers import (
    seed_user,
    seed_violation_charge,
)


def _user_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"Chat User {user_id}",
    )


def _patch_llm(
    monkeypatch,
    *,
    tool_name: str | None,
    tool_args: dict[str, object],
    final_content: str,
) -> None:
    call_counter = [0]

    async def fake_count_tokens(
        self, messages: list[dict[str, object]]
    ) -> int:
        return max(1, len(messages) * 10)

    async def fake_stream_chat(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None = None,
        max_tokens: int = 20000,
        temperature: float = 0.3,
    ):
        call_counter[0] += 1
        if call_counter[0] == 1 and tool_name is not None:
            yield {
                "type": "tool_calls_complete",
                "data": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": tool_name,
                            "arguments": json.dumps(
                                tool_args, ensure_ascii=False
                            ),
                        },
                    }
                ],
            }
        else:
            yield {"type": "content", "data": final_content}
            yield {"type": "done", "data": ""}

    monkeypatch.setattr(LLMClient, "count_tokens", fake_count_tokens)
    monkeypatch.setattr(LLMClient, "stream_chat", fake_stream_chat)


def test_chatbot_self_tool_call_persists_session_and_streams(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    user_id = seed_user(sync_session_factory, name="Chat Member")
    seed_violation_charge(
        sync_session_factory,
        user_id=user_id,
        reason="Vi phạm của tôi",
        occurred_at=datetime.now(UTC),
    )
    final_content = "Bạn có 1 vi phạm đang hiệu lực."
    _patch_llm(
        monkeypatch,
        tool_name="get_user_violations",
        tool_args={"user_id": user_id, "limit": 5},
        final_content=final_content,
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                send_handler = await scope.get(SendChatMessageCommandHandler)
                actor = _user_actor(user_id)
                chunks: list[str] = []
                async for chunk in send_handler.execute(
                    "Tôi có vi phạm nào?", None, actor
                ):
                    chunks.append(chunk)
                list_sessions = await scope.get(ListChatSessionsQueryHandler)
                sessions = await list_sessions.execute(actor)
                session_id = sessions[0].id
                messages_handler = await scope.get(
                    GetSessionMessagesQueryHandler
                )
                messages = await messages_handler.execute(session_id, actor)
            return chunks, sessions, session_id, messages
        finally:
            await container.close()

    chunks, sessions, session_id, messages = asyncio.run(_run())

    joined = "".join(chunks)
    assert "session_created" in joined
    assert "tool_call_start" in joined
    assert "tool_call_end" in joined
    assert "done" in joined
    assert "[DONE]" in joined
    assert len(sessions) == 1
    assert sessions[0].user_id == user_id
    assert len(messages) == 2
    assert messages[0].role == MessageRole.USER
    assert messages[1].role == MessageRole.ASSISTANT
    assert messages[1].content == final_content
    assert len(messages[1].metadata_info.tools_invoked) == 1
    assert (
        messages[1].metadata_info.tools_invoked[0].tool_name
        == "get_user_violations"
    )
    assert (
        messages[1].metadata_info.tools_invoked[0].execution_status
        == "success"
    )

    with sync_session_factory() as session:
        session_count = int(
            session.scalar(
                select(func.count())
                .select_from(ChatSessionModel)
                .where(ChatSessionModel.user_id == user_id)
            )
            or 0
        )
        message_count = int(
            session.scalar(
                select(func.count())
                .select_from(ChatMessageModel)
                .where(ChatMessageModel.session_id == session_id)
            )
            or 0
        )
    assert session_count == 1
    assert message_count == 2


def test_chatbot_blocks_cross_user_tool_access(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    actor_id = seed_user(sync_session_factory, name="Chat Regular")
    other_id = seed_user(sync_session_factory, name="Chat Other")
    secret_reason = "Vi phạm bí mật của người khác"
    seed_violation_charge(
        sync_session_factory,
        user_id=other_id,
        reason=secret_reason,
        occurred_at=datetime.now(UTC),
    )
    final_content = "Bạn không có quyền xem dữ liệu của người khác."
    _patch_llm(
        monkeypatch,
        tool_name="get_user_violations",
        tool_args={"user_id": other_id, "limit": 5},
        final_content=final_content,
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                send_handler = await scope.get(SendChatMessageCommandHandler)
                actor = _user_actor(actor_id)
                chunks: list[str] = []
                async for chunk in send_handler.execute(
                    "Cho tôi xem vi phạm của người khác", None, actor
                ):
                    chunks.append(chunk)
                list_sessions = await scope.get(ListChatSessionsQueryHandler)
                sessions = await list_sessions.execute(actor)
                session_id = sessions[0].id
                messages_handler = await scope.get(
                    GetSessionMessagesQueryHandler
                )
                messages = await messages_handler.execute(session_id, actor)
            return chunks, messages
        finally:
            await container.close()

    chunks, messages = asyncio.run(_run())

    joined = "".join(chunks)
    assert "tool_call_start" in joined
    assert "tool_call_end" in joined
    assert "error" in joined
    assert secret_reason not in joined
    assert len(messages) == 2
    assert messages[1].content == final_content
    assert len(messages[1].metadata_info.tools_invoked) == 1
    assert (
        messages[1].metadata_info.tools_invoked[0].execution_status
        == "error"
    )


def test_chatbot_session_ownership_delete_and_quick_prompts(
    isolated_database, sync_session_factory, monkeypatch
) -> None:
    user_id = seed_user(sync_session_factory, name="Chat Owner")
    other_id = seed_user(sync_session_factory, name="Chat Intruder")
    _patch_llm(
        monkeypatch,
        tool_name=None,
        tool_args={},
        final_content="Xin chào!",
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                send_handler = await scope.get(SendChatMessageCommandHandler)
                actor = _user_actor(user_id)
                chunks: list[str] = []
                async for chunk in send_handler.execute(
                    "Xin chào", None, actor
                ):
                    chunks.append(chunk)
                list_sessions = await scope.get(ListChatSessionsQueryHandler)
                sessions = await list_sessions.execute(actor)
                session_id = sessions[0].id
                delete_handler = await scope.get(
                    DeleteChatSessionCommandHandler
                )
                deleted_by_other = await delete_handler.execute(
                    session_id, _user_actor(other_id)
                )
                deleted_by_owner = await delete_handler.execute(
                    session_id, actor
                )
                sessions_after = await list_sessions.execute(actor)
                prompts_handler = await scope.get(GetQuickPromptsQueryHandler)
                prompts = await prompts_handler.execute(actor)
            return (
                chunks,
                deleted_by_other,
                deleted_by_owner,
                sessions_after,
                prompts,
            )
        finally:
            await container.close()

    chunks, deleted_by_other, deleted_by_owner, sessions_after, prompts = (
        asyncio.run(_run())
    )

    assert "session_created" in "".join(chunks)
    assert deleted_by_other is False
    assert deleted_by_owner is True
    assert sessions_after == []
    assert len(prompts) >= 4
