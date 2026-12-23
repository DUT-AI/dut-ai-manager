"""ReconcileActiveHomeworksCommandHandler — periodic Layer-2 Quiz sync for active homeworks."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from loguru import logger

from app.homework.application.commands.sync_homework import (
    SyncHomeworkFromQuizCommandHandler,
)
from app.homework.domain.ports import HomeworkRepositoryPort
from app.shared.domain.datetime_types import ensure_utc


class ReconcileActiveHomeworksCommandHandler:
    """Reconciles recent/upcoming homeworks against Quiz API to heal dropped webhooks."""

    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        sync_homework: SyncHomeworkFromQuizCommandHandler,
    ) -> None:
        self._homework_repo = homework_repo
        self._sync_homework = sync_homework

    async def execute(self, lookback_days: int = 7) -> int:
        now = datetime.now(UTC)
        cutoff = now - timedelta(days=lookback_days)
        homeworks = await self._homework_repo.get_all()
        synced_count = 0
        for hw in homeworks:
            if hw.id is None or not hw.effective_slug:
                continue
            if ensure_utc(hw.deadline) < cutoff:
                continue
            try:
                await self._sync_homework.execute(
                    hw.id, sync_submissions=True, source="worker_reconcile"
                )
                synced_count += 1
            except Exception as exc:
                logger.warning(
                    f"[ReconcileActiveHomeworks] Sync failed for hw_id={hw.id}: {exc}"
                )
        logger.info(
            f"[ReconcileActiveHomeworks] Reconciled {synced_count} active homeworks"
        )
        return synced_count


__all__ = ["ReconcileActiveHomeworksCommandHandler"]
