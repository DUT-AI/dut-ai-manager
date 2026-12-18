"""Outbox relay runner: claim -> handle -> complete / retry / dead-letter.

Multiple Worker processes may run this loop concurrently: claiming uses
``SELECT ... FOR UPDATE SKIP LOCKED`` so every event is processed exactly once.
"""

from __future__ import annotations

import asyncio

from dishka import AsyncContainer
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.shared.domain.outbox import OutboxEventRecord
from app.shared.infrastructure.outbox_repository import AsyncOutboxRepository
from app.worker.registry import OutboxHandlerRegistry


class OutboxRelayRunner:
    """Drain due ``PENDING`` outbox events into their registered handlers."""

    def __init__(
        self,
        container: AsyncContainer,
        registry: OutboxHandlerRegistry,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        *,
        batch_size: int = 20,
        poll_interval_seconds: float = 1.0,
        base_retry_seconds: int = 15,
        max_backoff_seconds: int = 3600,
    ) -> None:
        self._container = container
        self._registry = registry
        self._session_factory = session_factory
        self._batch_size = batch_size
        self._poll_interval_seconds = poll_interval_seconds
        self._base_retry_seconds = base_retry_seconds
        self._max_backoff_seconds = max_backoff_seconds

    async def run_once(self, batch_size: int | None = None) -> int:
        """Claim and process one batch; return the number of events handled."""
        limit = batch_size if batch_size is not None else self._batch_size
        processed = 0

        async with self._container() as scope:
            repository = await scope.get(AsyncOutboxRepository)
            records = await repository.claim_pending_batch(limit)

            for record in records:
                try:
                    await self._dispatch(record)
                except Exception as exc:  # noqa: BLE001 - retry any handler failure
                    logger.warning(
                        f"Outbox event {record.id} failed "
                        f"({record.event_type}): {exc}"
                    )
                    await repository.mark_retry_or_dead_letter(
                        record.id,
                        str(exc),
                        base_delay_seconds=self._base_retry_seconds,
                        max_backoff_seconds=self._max_backoff_seconds,
                    )
                else:
                    await repository.mark_completed(record.id)
                processed += 1

        return processed

    async def run_forever(self, stop_event: asyncio.Event) -> None:
        """Poll until ``stop_event`` is set, sleeping only when idle."""
        while not stop_event.is_set():
            try:
                processed = await self.run_once()
            except Exception as exc:  # noqa: BLE001 - keep the worker alive
                logger.error(f"Outbox relay batch failed: {exc}")
                processed = 0

            if processed:
                continue

            try:
                await asyncio.wait_for(
                    stop_event.wait(), timeout=self._poll_interval_seconds
                )
            except TimeoutError:
                continue

    async def _dispatch(self, record: OutboxEventRecord) -> None:
        handlers = self._registry.get_handlers(record.event_type)
        if not handlers:
            logger.warning(
                f"No handler registered for outbox event type "
                f"'{record.event_type}' ({record.id})"
            )
            return

        # Dedicated Dishka request scope per event: isolated AsyncSession.
        async with self._container() as event_scope:
            for handler_cls in handlers:
                handler = await event_scope.get(handler_cls)
                await handler.handle(record)


__all__ = ["OutboxRelayRunner"]
