"""Asynchronous repository for the transactional outbox.

All claim/complete/retry operations are short, self-contained write
transactions so that multiple Worker processes can call them concurrently.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.domain.exceptions import (
    EntityNotFoundError,
    InvalidStateTransitionError,
)
from app.shared.domain.outbox import OutboxEventRecord, OutboxStatus
from app.shared.infrastructure.outbox_model import OutboxEventModel


def _as_uuid(event_id: UUID | str) -> UUID:
    return event_id if isinstance(event_id, UUID) else UUID(str(event_id))


class AsyncOutboxRepository:
    """Persistence gateway for ``outbox_events`` on an :class:`AsyncSession`."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_events(self, events: Iterable[OutboxEventRecord]) -> None:
        """Insert records inside the caller's transaction (does NOT commit)."""
        self.session.add_all([OutboxEventModel.from_record(event) for event in events])
        await self.session.flush()

    async def claim_pending_batch(
        self,
        batch_size: int,
        *,
        now: datetime | None = None,
    ) -> list[OutboxEventRecord]:
        """Claim up to ``batch_size`` due events with ``FOR UPDATE SKIP LOCKED``."""
        if batch_size <= 0:
            return []

        reference_time = now or datetime.now(UTC)
        stmt = (
            select(OutboxEventModel)
            .where(
                OutboxEventModel.status == OutboxStatus.PENDING.value,
                OutboxEventModel.available_at <= reference_time,
            )
            .order_by(
                OutboxEventModel.available_at.asc(),
                OutboxEventModel.created_at.asc(),
            )
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        models: Sequence[OutboxEventModel] = (
            await self.session.scalars(stmt)
        ).all()
        records = [model.to_record() for model in models]

        for model in models:
            model.status = OutboxStatus.PROCESSING.value

        await self.session.commit()
        return records

    async def mark_completed(self, event_id: UUID | str) -> None:
        """Mark one claimed event as successfully processed."""
        model = await self._get_model(event_id)
        model.status = OutboxStatus.COMPLETED.value
        model.processed_at = datetime.now(UTC)
        model.last_error = None
        await self.session.commit()

    async def mark_retry_or_dead_letter(
        self,
        event_id: UUID | str,
        error_message: str,
        *,
        base_delay_seconds: int,
        max_backoff_seconds: int,
    ) -> OutboxStatus:
        """Back off, or move the event to ``DEAD_LETTER`` once retries exhaust."""
        model = await self._get_model(event_id)
        new_retry = model.retry_count + 1
        now = datetime.now(UTC)

        model.retry_count = new_retry
        model.last_error = error_message

        if new_retry >= model.max_retries:
            model.status = OutboxStatus.DEAD_LETTER.value
            model.processed_at = now
            await self.session.commit()
            return OutboxStatus.DEAD_LETTER

        delay_seconds = min(
            max_backoff_seconds,
            base_delay_seconds * (2 ** (new_retry - 1)),
        )
        model.status = OutboxStatus.PENDING.value
        model.processed_at = None
        model.available_at = now + timedelta(seconds=delay_seconds)
        await self.session.commit()
        return OutboxStatus.PENDING

    async def replay_dead_letter(self, event_id: UUID | str) -> OutboxEventRecord:
        """Return one ``DEAD_LETTER`` event to ``PENDING`` with a reset counter."""
        model = await self._get_model(event_id)
        if model.status != OutboxStatus.DEAD_LETTER.value:
            raise InvalidStateTransitionError(
                "Chỉ có thể phát lại sự kiện đang ở trạng thái DEAD_LETTER",
                details={"event_id": str(model.id), "status": model.status},
            )

        model.status = OutboxStatus.PENDING.value
        model.retry_count = 0
        model.available_at = datetime.now(UTC)
        model.processed_at = None
        model.last_error = None
        await self.session.commit()
        return model.to_record()

    async def replay_all_dead_letters(self, event_type: str | None = None) -> int:
        """Replay every ``DEAD_LETTER`` event (optionally filtered by type)."""
        stmt = select(OutboxEventModel).where(
            OutboxEventModel.status == OutboxStatus.DEAD_LETTER.value
        )
        if event_type is not None:
            stmt = stmt.where(OutboxEventModel.event_type == event_type)

        models = list((await self.session.scalars(stmt)).all())
        now = datetime.now(UTC)
        for model in models:
            model.status = OutboxStatus.PENDING.value
            model.retry_count = 0
            model.available_at = now
            model.processed_at = None
            model.last_error = None

        await self.session.commit()
        return len(models)

    async def _get_model(self, event_id: UUID | str) -> OutboxEventModel:
        model = await self.session.get(OutboxEventModel, _as_uuid(event_id))
        if model is None:
            raise EntityNotFoundError(
                "Không tìm thấy sự kiện Outbox",
                details={"event_id": str(event_id)},
            )
        return model


__all__ = ["AsyncOutboxRepository"]
