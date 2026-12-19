"""Unit tests for the Agent domain service (ReAct loop, pruning, duplicate guard).

The legacy ``app.chatbot.infrastructure.tools_registry`` module was removed by
``specs/083-phase6-utilities-reports-chatbot`` task T025 in favour of the
principal-scoped registry in ``app/chatbot/infrastructure/tools/registry.py``,
so the registry is now built from a list of ``BaseChatbotTool`` instances and no
longer needs a database session.
"""

from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

import pytest

from app.chatbot.domain.agent import Agent
from app.chatbot.domain.entity import ChatMessage
from app.chatbot.domain.value_objects import MessageRole
from app.chatbot.infrastructure.tools.base import BaseChatbotTool
from app.chatbot.infrastructure.tools.registry import ChatbotToolRegistry
from app.core.principal import AuthPrincipal, PrincipalType


class MockLLMClient:
    model = "mock-model"

    def __init__(self, responses: list[list[dict[str, Any]]] | None = None) -> None:
        self.responses = responses or []
        self.call_count = 0

    async def count_tokens(self, messages: list[dict[str, Any]]) -> int:
        total_chars = sum(len(str(m.get("content") or "")) for m in messages)
        return max(1, total_chars // 4)

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> AsyncGenerator[dict[str, Any], None]:
        self.call_count += 1
        if self.call_count <= len(self.responses):
            for chunk in self.responses[self.call_count - 1]:
                yield chunk
        else:
            yield {"type": "content", "data": "Default response"}


class ViolationsToolDouble(BaseChatbotTool):
    """Test tool standing in for ``get_user_violations``."""

    name = "get_user_violations"
    description = "Tra cứu vi phạm của thành viên."
    parameters: dict[str, Any] = {"type": "object", "properties": {}, "required": []}
    required_permissions: list[str] = []

    def __init__(self) -> None:
        self.calls = 0

    async def execute(
        self, args: dict[str, Any], principal: AuthPrincipal
    ) -> dict[str, Any]:
        self.calls += 1
        return {"user_id": principal.user_id, "active_violation_count": 0}


def _actor(user_id: int = 1) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name="Member",
        email="member@dut.vn",
    )


@pytest.fixture
def tool_double() -> ViolationsToolDouble:
    return ViolationsToolDouble()


@pytest.fixture
def tool_registry(tool_double: ViolationsToolDouble) -> ChatbotToolRegistry:
    return ChatbotToolRegistry([tool_double])


@pytest.mark.asyncio
async def test_agent_run_stream_emits_expected_events(
    tool_registry: ChatbotToolRegistry,
) -> None:
    """Verify that Agent.run_stream emits iteration_step, reasoning, content, and complete event."""
    responses = [
        [
            {"type": "reasoning", "data": "Thinking process..."},
            {"type": "content", "data": "Xin chào, tôi là trợ lý DUT AI."},
            {
                "type": "usage",
                "data": {
                    "usage": {"total_tokens": 42},
                    "timings": {"predicted_per_second": 100.0},
                },
            },
        ]
    ]
    mock_llm = MockLLMClient(responses)
    agent = Agent(llm_client=mock_llm, tool_registry=tool_registry, max_iterations=3)

    messages = [
        ChatMessage(session_id=uuid4(), role=MessageRole.USER, content="Xin chào")
    ]

    events = [event async for event in agent.run_stream(messages, _actor())]
    event_types = [e.event_type for e in events]

    assert "iteration_step" in event_types
    assert "reasoning" in event_types
    assert "content" in event_types
    assert "complete" in event_types

    complete_event = next(e for e in events if e.event_type == "complete")
    assert complete_event.data.content == "Xin chào, tôi là trợ lý DUT AI."
    meta = complete_event.data.metadata
    assert meta.model_name == "mock-model"
    assert meta.reasoning_content == "Thinking process..."
    assert meta.usage == {"total_tokens": 42}


@pytest.mark.asyncio
async def test_agent_detects_duplicate_tool_calls(
    tool_double: ViolationsToolDouble,
    tool_registry: ChatbotToolRegistry,
) -> None:
    """Verify Agent detects duplicate tool calls and skips duplicate execution."""
    responses = [
        # Turn 1: Call get_user_violations
        [
            {
                "type": "tool_calls_complete",
                "data": [
                    {
                        "id": "c1",
                        "function": {
                            "name": "get_user_violations",
                            "arguments": "{}",
                        },
                    }
                ],
            }
        ],
        # Turn 2: Attempt to call the exact same tool with identical arguments
        [
            {
                "type": "tool_calls_complete",
                "data": [
                    {
                        "id": "c2",
                        "function": {
                            "name": "get_user_violations",
                            "arguments": "{}",
                        },
                    }
                ],
            }
        ],
        # Turn 3: Deliver final answer
        [{"type": "content", "data": "Đã tổng hợp kết quả vi phạm."}],
    ]
    mock_llm = MockLLMClient(responses)
    agent = Agent(llm_client=mock_llm, tool_registry=tool_registry, max_iterations=5)

    messages = [
        ChatMessage(
            session_id=uuid4(), role=MessageRole.USER, content="Kiểm tra vi phạm"
        )
    ]

    events = [event async for event in agent.run_stream(messages, _actor())]
    tool_end_events = [e for e in events if e.event_type == "tool_call_end"]

    assert len(tool_end_events) == 2
    assert tool_end_events[0].data["status"] == "success"
    assert tool_end_events[1].data["status"] == "duplicate_skipped"
    assert tool_double.calls == 1


@pytest.mark.asyncio
async def test_agent_context_pruning_only_on_threshold_overflow(
    tool_registry: ChatbotToolRegistry,
) -> None:
    """Verify that Agent context pruning triggers ONLY when token threshold is actually exceeded."""
    mock_llm = MockLLMClient()
    agent = Agent(llm_client=mock_llm, tool_registry=tool_registry)

    # 1. Under threshold -> No pruning
    messages_under = [
        {"role": "user", "content": "Hello"},
        {"role": "tool", "content": "A" * 1000},
    ]
    await agent.prune_context_if_needed(messages_under, max_threshold=5000)
    assert len(messages_under[1]["content"]) == 1000

    # 2. Exceeding threshold -> Pruned
    messages_over = [
        {"role": "user", "content": "Hello"},
        {"role": "tool", "content": "B" * 10000},
    ]
    await agent.prune_context_if_needed(messages_over, max_threshold=1000)
    assert "... [Dữ liệu đã được tóm tắt" in messages_over[1]["content"]


@pytest.mark.asyncio
async def test_agent_auto_nudges_when_promise_without_tool_call(
    tool_double: ViolationsToolDouble,
    tool_registry: ChatbotToolRegistry,
) -> None:
    """Verify Agent detects promise without tool call, nudges the model, and completes execution."""
    responses = [
        # Turn 1: Model promises to look up but does NOT emit tool calls
        [
            {
                "type": "content",
                "data": "Vui lòng chờ một chút để tôi tra cứu thông tin này.",
            },
        ],
        # Turn 2: After being nudged by system, model issues real tool call
        [
            {
                "type": "tool_calls_complete",
                "data": [
                    {
                        "id": "c1",
                        "function": {
                            "name": "get_user_violations",
                            "arguments": "{}",
                        },
                    }
                ],
            }
        ],
        # Turn 3: Model delivers final synthesized answer
        [
            {"type": "content", "data": "Dưới đây là kết quả tra cứu: Bạn có 0 vi phạm."},
        ],
    ]
    mock_llm = MockLLMClient(responses)
    agent = Agent(llm_client=mock_llm, tool_registry=tool_registry, max_iterations=5)

    messages = [
        ChatMessage(
            session_id=uuid4(), role=MessageRole.USER, content="Tra cứu cho tôi"
        )
    ]

    events = [event async for event in agent.run_stream(messages, _actor())]
    complete_event = next(e for e in events if e.event_type == "complete")

    assert "Dưới đây là kết quả tra cứu" in complete_event.data.content
    assert len(complete_event.data.metadata.tools_invoked) == 1
    assert (
        complete_event.data.metadata.tools_invoked[0].tool_name
        == "get_user_violations"
    )
    assert tool_double.calls == 1
    # The nudge re-entered the loop instead of completing on the promise turn.
    assert mock_llm.call_count == 3
