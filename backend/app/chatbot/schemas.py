"""Frozen schemas for the ``chatbot`` module."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.chatbot.domain.value_objects import ChatMessageMetadata, MessageRole


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class SendChatRequest(_FrozenDto):
    message: str = Field(
        ..., min_length=1, max_length=4000, description="Nội dung câu hỏi của người dùng"
    )
    session_id: UUID | None = Field(
        default=None, description="ID phiên trò chuyện (nếu có)"
    )


class ChatMessageDto(_FrozenDto):
    id: UUID
    session_id: UUID
    role: MessageRole
    content: str
    metadata_info: ChatMessageMetadata
    created_at: datetime


class QuickPromptItem(_FrozenDto):
    label: str
    prompt: str
    category: str = Field(..., description="'personal' hoặc 'administrative'")


__all__ = ["ChatMessageDto", "QuickPromptItem", "SendChatRequest"]
