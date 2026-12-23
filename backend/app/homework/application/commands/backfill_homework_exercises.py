"""BackfillHomeworkExercisesCommandHandler — normalizes exercise catalogs."""

from __future__ import annotations

from loguru import logger

from app.homework.application.commands.sync_homework import (
    SyncHomeworkFromQuizCommandHandler,
)
from app.homework.application.dtos import (
    BackfillFailedItem,
    BackfillHomeworkExercisesResult,
)
from app.homework.domain.ports import HomeworkRepositoryPort


class BackfillHomeworkExercisesCommandHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        sync_homework: SyncHomeworkFromQuizCommandHandler,
    ) -> None:
        self._homework_repo = homework_repo
        self._sync_homework = sync_homework

    async def execute(
        self, sync_submissions: bool = True
    ) -> BackfillHomeworkExercisesResult:
        all_homeworks = await self._homework_repo.get_all(limit=1000)
        succeeded = 0
        skipped_no_slug = 0
        failed_details: list[BackfillFailedItem] = []
        for hw in all_homeworks:
            if not hw.id:
                continue
            if not hw.effective_slug:
                skipped_no_slug += 1
                continue
            try:
                await self._sync_homework.execute(
                    hw.id, sync_submissions=sync_submissions
                )
                succeeded += 1
            except Exception as exc:
                logger.warning(
                    f"[BackfillExercises] Lỗi đồng bộ homework_id={hw.id} "
                    f"('{hw.title}'): {exc}"
                )
                failed_details.append(
                    BackfillFailedItem(
                        homework_id=hw.id, title=hw.title, error=str(exc)
                    )
                )
        return BackfillHomeworkExercisesResult(
            total_homeworks=len(all_homeworks),
            succeeded=succeeded,
            skipped_no_slug=skipped_no_slug,
            failed=len(failed_details),
            failed_details=failed_details,
        )


__all__ = ["BackfillHomeworkExercisesCommandHandler"]
