"""CheckOverdueHomeworkCommandHandler — pre-overdue reconciliation sync + overdue outbox events."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from loguru import logger

from app.homework.application.commands.sync_homework import (
    SyncHomeworkFromQuizCommandHandler,
)
from app.homework.domain.constants import HOMEWORK_VIOLATION_CHECK_DELAY_DAYS
from app.homework.domain.homework import Homework as HomeworkEntity
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.value_objects import CompletionStatus, DueHomeworkAssignment
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CheckOverdueHomeworkCommandHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        uow: AsyncUnitOfWork,
        sync_homework: SyncHomeworkFromQuizCommandHandler | None = None,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo
        self._uow = uow
        self._sync_homework = sync_homework

    async def execute(self, target_date: date | None = None) -> int:
        """Reconcile Quiz submissions first, then scan every assignee whose deadline fell on ``target_date``."""
        if target_date is None:
            now = datetime.now(UTC)
            today_vn = now.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()
            target_date = today_vn - timedelta(
                days=HOMEWORK_VIOLATION_CHECK_DELAY_DAYS
            )
        due_assignments = await self._assignee_repo.get_by_deadline_date(target_date)
        if not due_assignments:
            logger.info(
                f"Không có bài tập nào có assignee deadline vào ngày {target_date}"
            )
            return 0

        hw_ids = sorted({item.homework_id for item in due_assignments})
        if self._sync_homework is not None:
            for hw_id in hw_ids:
                try:
                    await self._sync_homework.execute(
                        hw_id, sync_submissions=True, source="worker_reconcile"
                    )
                except Exception as exc:
                    logger.warning(
                        f"[CheckOverdueHomework] Pre-overdue sync failed for hw_id={hw_id}: {exc}"
                    )

        exercises_by_hw = await self._exercise_repo.get_active_by_homework_ids(
            hw_ids
        )
        overdue_events_count = 0
        async with self._uow:
            for assignment in due_assignments:
                if await self._process_assignment(
                    assignment,
                    exercises_by_hw.get(assignment.homework_id, []),
                ):
                    overdue_events_count += 1
            await self._uow.commit()
        logger.info(
            f"Quét {len(due_assignments)} bài tập đến hạn ngày {target_date}: "
            f"phát hiện {overdue_events_count} lượt trễ hạn"
        )
        return overdue_events_count

    async def _process_assignment(
        self, assignment: DueHomeworkAssignment, required_exercises: list
    ) -> bool:
        homework = await self._homework_repo.get_by_id(assignment.homework_id)
        if not isinstance(homework, HomeworkEntity):
            homework = HomeworkEntity(
                id=assignment.homework_id,
                title=assignment.homework_title,
                requires_coding=assignment.requires_coding,
                requires_game=assignment.requires_game,
                slug=assignment.slug,
            )
        submissions = await self._submission_repo.get_submissions_by_user(
            assignment.homework_id, assignment.user_id
        )
        evaluation = homework.evaluate_submissions(
            submissions,
            required_exercises=required_exercises,
            deadline=assignment.deadline,
        )
        if evaluation.is_completed_on_time:
            return False
        if evaluation.completion_status == CompletionStatus.COMPLETED:
            # Completed late: still emit overdue event through the aggregate.
            pass
        if homework.id is None:
            return False
        homework.record_overdue_detected(
            assignment.user_id, assignment.deadline
        )
        self._uow.track(homework, aggregate_type="homework")
        return True


__all__ = ["CheckOverdueHomeworkCommandHandler"]
