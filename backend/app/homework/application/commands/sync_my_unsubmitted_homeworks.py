"""SyncMyUnsubmittedHomeworksCommandHandler — student-triggered sync (max 10)."""

from __future__ import annotations

from datetime import UTC, datetime

from loguru import logger

from app.homework.application.commands.sync_homework import (
    SyncHomeworkFromQuizCommandHandler,
)
from app.homework.application.dtos import SyncHomeworkResult, SyncMyHomeworksResult
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.value_objects import CompletionStatus

MAX_HOMEWORKS_PER_USER_SYNC = 10


class SyncMyUnsubmittedHomeworksCommandHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        sync_homework: SyncHomeworkFromQuizCommandHandler,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo
        self._sync_homework = sync_homework

    async def execute(self, user_id: int) -> SyncMyHomeworksResult:
        assigned = await self._homework_repo.get_all_assigned_to_user(
            user_id=user_id, deleted=False
        )
        if not assigned:
            return SyncMyHomeworksResult()
        now = datetime.now(UTC)
        hw_ids = [hw.id for hw in assigned if hw.id is not None]
        user_submissions = (
            await self._submission_repo.get_user_submissions_for_homeworks(
                homework_ids=hw_ids, user_id=user_id
            )
        )
        user_deadlines = (
            await self._assignee_repo.get_user_deadlines_for_homeworks(
                hw_ids, user_id
            )
        )
        exercises_by_hw = await self._exercise_repo.get_active_by_homework_ids(
            hw_ids
        )
        subs_by_hw: dict[int, list] = {}
        for sub in user_submissions:
            subs_by_hw.setdefault(sub.homework_id, []).append(sub)

        candidates = []
        for hw in assigned:
            if not hw.id or not hw.effective_slug:
                continue
            eval_result = hw.evaluate_submissions(
                subs_by_hw.get(hw.id, []),
                required_exercises=exercises_by_hw.get(hw.id, []),
                deadline=user_deadlines.get(hw.id),
                reference_time=now,
            )
            if eval_result.completion_status != CompletionStatus.COMPLETED:
                candidates.append(hw)
            if len(candidates) >= MAX_HOMEWORKS_PER_USER_SYNC:
                break

        results: list[SyncHomeworkResult] = []
        failed_ids: list[int] = []
        for hw in candidates:
            assert hw.id is not None
            try:
                results.append(await self._sync_homework.execute(hw.id))
            except Exception as exc:
                logger.warning(
                    f"[SyncMyHomeworks] Đồng bộ thất bại homework_id={hw.id} "
                    f"cho user_id={user_id}: {exc}"
                )
                failed_ids.append(hw.id)
        return SyncMyHomeworksResult(
            total_checked=len(candidates),
            synced_count=len(results),
            failed_count=len(failed_ids),
            results=results,
            failed_homework_ids=failed_ids,
        )


__all__ = ["MAX_HOMEWORKS_PER_USER_SYNC", "SyncMyUnsubmittedHomeworksCommandHandler"]
