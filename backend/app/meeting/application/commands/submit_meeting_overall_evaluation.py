"""SubmitMeetingOverallEvaluationCommandHandler — trainer overall evaluation."""

from __future__ import annotations

from datetime import UTC, datetime

from app.meeting.application.ports import (
    MeetingOverallEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.application.support import load_users
from app.meeting.domain.evaluation import (
    EvaluationScoreItem,
    MeetingOverallEvaluation,
)
from app.meeting.schemas import (
    MeetingOverallEvaluationResponse,
    SubmitMeetingOverallEvaluationRequest,
)
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort


class SubmitMeetingOverallEvaluationCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._overall_eval_repo = overall_eval_repo
        self._uow = uow
        self._user_query = user_query

    async def execute(
        self,
        meeting_id: int,
        trainer_id: int,
        data: SubmitMeetingOverallEvaluationRequest,
        *,
        is_admin: bool = False,
    ) -> MeetingOverallEvaluationResponse:
        async with self._uow:
            meeting = await self._meeting_repo.get_by_id(meeting_id)
            if meeting is None:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
                )

            if not is_admin:
                is_trainer = meeting.is_trainer(trainer_id)
                is_creator = (
                    meeting.created_by is not None
                    and meeting.created_by == trainer_id
                )
                if not (is_trainer or is_creator):
                    raise ForbiddenError(
                        "Bạn không có quyền đánh giá buổi học này"
                    )

            now = datetime.now(UTC)
            is_open, message = meeting.is_evaluation_open(now)
            if not is_open:
                raise ValidationDomainError(message)

            score_items = [
                EvaluationScoreItem(criteria_code=item.criteria_code, score=item.score)
                for item in data.scores
            ]

            existing = await self._overall_eval_repo.get_by_meeting_id(meeting_id)
            if existing is not None:
                existing.scores = score_items
                existing.general_feedback = data.general_feedback
                existing.trainer_id = trainer_id
                existing.calculate_average()
                existing.updated_at = now
                saved = await self._overall_eval_repo.save(existing)
            else:
                overall_eval = MeetingOverallEvaluation(
                    meeting_id=meeting_id,
                    trainer_id=trainer_id,
                    scores=score_items,
                    general_feedback=data.general_feedback,
                    created_at=now,
                    updated_at=now,
                )
                overall_eval.calculate_average()
                saved = await self._overall_eval_repo.save(overall_eval)
            await self._uow.commit()

        users = await load_users(self._user_query, {trainer_id})
        return MeetingOverallEvaluationResponse.from_domain(saved, users)


__all__ = ["SubmitMeetingOverallEvaluationCommandHandler"]
