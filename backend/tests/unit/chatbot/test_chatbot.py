"""Unit tests for Chatbot domain entities and context pruning."""

from __future__ import annotations

from typing import Any

import pytest

from app.chatbot.domain.agent import Agent
from app.chatbot.domain.entity import ChatSession


def test_chat_session_title_truncation() -> None:
    """Verify title generation truncates to 50 characters with ellipsis."""
    session = ChatSession(user_id=1)
    long_msg = "A" * 70
    session.update_title_from_first_message(long_msg)
    assert len(session.title) == 53
    assert session.title.endswith("...")


@pytest.mark.asyncio
async def test_agent_loop_context_pruning_only_on_threshold_overflow() -> None:
    """Verify context pruning triggers ONLY when token threshold is exceeded."""

    class SimpleMockLLM:
        async def count_tokens(self, messages: list[dict[str, Any]]) -> int:
            total_chars = sum(len(str(m.get("content") or "")) for m in messages)
            return max(1, total_chars // 4)

    agent = Agent(llm_client=SimpleMockLLM(), tool_registry=None)  # type: ignore[arg-type]

    messages_under = [
        {"role": "user", "content": "Hello"},
        {"role": "tool", "content": "A" * 1000},
    ]
    await agent.prune_context_if_needed(messages_under, max_threshold=5000)
    assert len(messages_under[1]["content"]) == 1000

    messages_over = [
        {"role": "user", "content": "Hello"},
        {"role": "tool", "content": "B" * 10000},
    ]
    await agent.prune_context_if_needed(messages_over, max_threshold=1000)
    assert "... [Dữ liệu đã được tóm tắt" in messages_over[1]["content"]
