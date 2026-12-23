"""Public contract for the ``chatbot`` module (Tier 10 — top of the DAG)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ChatSessionSummaryDto(_FrozenDto):
    id: UUID
    user_id: int
    title: str
    created_at: datetime
    updated_at: datetime
