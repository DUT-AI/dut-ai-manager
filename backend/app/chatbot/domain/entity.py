"""Pure chatbot domain entities."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from pydantic import Field

from app.chatbot.domain.value_objects import ChatMessageMetadata, MessageRole
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.base_entity import BaseUuidEntity
from app.shared.domain.uuid_utils import uuid7


class ChatMessage(BaseUuidEntity):
    """One message row inside a chat session."""

    session_id: UUID
    role: MessageRole
    content: str
    metadata_info: ChatMessageMetadata = Field(
        default_factory=ChatMessageMetadata
    )


class ChatSession(AggregateRoot[UUID]):
    """Chat session aggregate owned by one user."""

    id: UUID = Field(default_factory=uuid7)
    user_id: int = Field(gt=0)
    title: str = "Cuộc trò chuyện mới"
    messages: list[ChatMessage] = Field(default_factory=list)

    def update_title_from_first_message(self, first_user_message: str) -> None:
        clean = first_user_message.strip()
        self.title = clean[:50] + ("..." if len(clean) > 50 else "")
        self.updated_at = datetime.now(UTC)


__all__ = ["ChatMessage", "ChatSession"]
