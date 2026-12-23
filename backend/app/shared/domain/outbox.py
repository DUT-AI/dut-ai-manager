"""Pure value objects describing the transactional Outbox table.

The ORM mapping lives in ``app.shared.infrastructure.outbox_model``; this module
must never import SQLAlchemy or any web framework.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class OutboxStatus(StrEnum):
    """Lifecycle of a transactional outbox record."""

    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    DEAD_LETTER = "DEAD_LETTER"


class OutboxEventRecord(BaseModel):
    """Immutable snapshot of one ``outbox_events`` row (maps all 12 columns)."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    event_type: str
    aggregate_type: str
    aggregate_id: str
    payload: dict[str, Any]
    status: OutboxStatus
    retry_count: int
    max_retries: int
    available_at: datetime
    processed_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime


__all__ = ["OutboxEventRecord", "OutboxStatus"]
