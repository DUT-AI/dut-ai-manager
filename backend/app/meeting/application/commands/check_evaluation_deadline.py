"""CheckEvaluationDeadlineCommandHandler — flag overdue meeting evaluations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.meeting.application.ports import (
    MeetingEvaluationRepositoryPort,
    MeetingOverallEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.domain.constants import (
    MEETING_EVALUATION_DEADLINE_HOURS,
    MEETING_EVALUATION_SCAN_WINDOW_DAYS,
)
from app.meeting.domain.value_objects import EvaluationType
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CheckEvaluationDeadlineCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._evaluation_repo = evaluation_repo
        self._overall_eval_repo = overall_eval_repo
        self._uow = uow

    async def execute(self) -> dict[str, int]:
        now = datetime.now(UTC)
        start_bound = now - timedelta(days=MEETING_EVALUATION_SCAN_WINDOW_DAYS)
        end_bound = now - timedelta(hours=MEETING_EVALUATION_DEADLINE_HOURS)

        meetings = await self._meeting_repo.list_for_evaluation_deadline(
            start_bound, end_bound
        )
        trainee_violations = 0
        trainer_violations = 0

        for meeting in meetings:
            if meeting.id is None or not meeting.trainers:
                continue
            async with self._uow:
                locked = await self._meeting_repo.get_by_id(
                    meeting.id, for_update=True
                )
                if locked is None or locked.id is None:
                    continue
                deadline = ensure_utc(locked.end_time) + timedelta(
                    hours=MEETING_EVALUATION_DEADLINE_HOURS
                )

                evals = await self._evaluation_repo.get_by_meeting(locked.id)
                joined_trainees = [
                    p
                    for p in locked.trainees
                    if locked.is_joined(p) and not locked.is_trainer(p.user_id)
                ]
                reviewers = {
                    e.reviewer_id
                    for e in evals
                    if e.evaluation_type == EvaluationType.TRAINEE_TO_TRAINER
                }
                for participant in joined_trainees:
                    if participant.user_id not in reviewers:
                        locked.record_evaluation_overdue(
                            participant.user_id, "TRAINEE", deadline
                        )
                        trainee_violations += 1

                if not await self._overall_eval_repo.exists_for_meeting(locked.id):
                    for trainer in locked.trainers:
                        locked.record_evaluation_overdue(
                            trainer.user_id, "TRAINER", deadline
                        )
                        trainer_violations += 1

                await self._meeting_repo.save(locked)
                self._uow.track(locked, aggregate_type="meeting")
                await self._uow.commit()

        return {
            "meetings_scanned": len(meetings),
            "trainee_violations_created": trainee_violations,
            "trainer_violations_created": trainer_violations,
        }


__all__ = ["CheckEvaluationDeadlineCommandHandler"]
