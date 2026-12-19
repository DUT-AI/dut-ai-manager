"""Pure chatbot value objects, loop state, context policy and ports."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.core.principal import AuthPrincipal


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class ToolCallRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    tool_name: str
    arguments: dict[str, object] = Field(default_factory=dict)
    execution_status: str = "success"
    iteration_index: int = 1


class ChatMessageMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    model_name: str = "ggml-org/gemma-4-e4b-it-GGUF:Q4_0"
    reasoning_content: str | None = None
    tools_invoked: list[ToolCallRecord] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    usage: dict[str, object] | None = None
    timings: dict[str, object] | None = None


class AgentStreamEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_type: str
    data: object


class AgentCompletionPayload(BaseModel):
    model_config = ConfigDict(frozen=True)

    content: str
    metadata: ChatMessageMetadata


@dataclass
class AgentLoopState:
    iteration: int = 0
    max_iterations: int = 5
    accumulated_content: str = ""
    accumulated_reasoning: str = ""
    executed_tools: list[ToolCallRecord] = field(default_factory=list)
    call_signatures: set[str] = field(default_factory=set)
    is_completed: bool = False

    def add_call_signature(
        self, tool_name: str, args: dict[str, object]
    ) -> bool:
        try:
            serialized_args = json.dumps(
                args, sort_keys=True, ensure_ascii=False
            )
        except (TypeError, ValueError):
            serialized_args = str(args)
        signature = f"{tool_name}:{serialized_args}"
        if signature in self.call_signatures:
            return False
        self.call_signatures.add(signature)
        return True


@dataclass(frozen=True, slots=True)
class ContextBudgetPolicy:
    threshold: int

    def exceeded(self, token_count: int) -> bool:
        return token_count >= self.threshold

    def summarize_tool_content(self, content: str) -> str:
        if len(content) > 300:
            return (
                content[:250]
                + "... [Dữ liệu đã được tóm tắt để tối ưu bộ nhớ context]"
            )
        return content


class LLMClientPort(Protocol):
    @property
    def model(self) -> str: ...

    async def count_tokens(
        self, messages: list[dict[str, object]]
    ) -> int: ...

    def stream_chat(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None = None,
    ) -> AsyncGenerator[dict[str, object], None]: ...


class ToolRegistryPort(Protocol):
    def get_tool_definitions(
        self, user: AuthPrincipal
    ) -> list[dict[str, object]]: ...

    async def execute_tool(
        self,
        tool_name: str,
        args: dict[str, object],
        user: AuthPrincipal,
    ) -> dict[str, object]: ...


__all__ = [
    "AgentCompletionPayload",
    "AgentLoopState",
    "AgentStreamEvent",
    "ChatMessageMetadata",
    "ContextBudgetPolicy",
    "LLMClientPort",
    "MessageRole",
    "ToolCallRecord",
    "ToolRegistryPort",
]
