"""SubmitTraineeEvaluationCommandHandler — trainee rates a meeting trainer."""

from __future__ import annotations

from datetime import UTC, datetime

from app.meeting.application.ports import (
    MeetingEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.application.support import load_users
from app.meeting.domain.evaluation import EvaluationScoreItem, MeetingEvaluation
from app.meeting.domain.value_objects import AttendanceStatus, EvaluationType
from app.meeting.schemas import EvaluationResponse, TraineeSubmitEvaluationRequest
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort


class SubmitTraineeEvaluationCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._evaluation_repo = evaluation_repo
        self._uow = uow
        self._user_query = user_query

    async def execute(
        self,
        meeting_id: int,
        reviewer_id: int,
        data: TraineeSubmitEvaluationRequest,
    ) -> EvaluationResponse:
        async with self._uow:
            meeting = await self._meeting_repo.get_by_id(meeting_id)
            if meeting is None:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
                )

            now = datetime.now(UTC)
            is_open, msg = meeting.is_evaluation_open(now)
            if not is_open:
                raise ValidationDomainError(msg)

            resolved_target_id = self._resolve_target_trainer_id(
                meeting=meeting,
                reviewer_id=reviewer_id,
                target_user_id=data.target_user_id,
            )

            participant = meeting.participant_for(reviewer_id)
            if participant is None:
                raise ForbiddenError(
                    "Bạn không thuộc danh sách tham gia buổi học này"
                )
            if participant.attendance_status not in (
                AttendanceStatus.CHECKED_IN,
                AttendanceStatus.CHECKED_OUT,
            ):
                raise ValidationDomainError(
                    "Bạn chỉ có thể đánh giá khi đã tham gia buổi học thực tế"
                )

            score_items = [
                EvaluationScoreItem(criteria_code=item.criteria_code, score=item.score)
                for item in data.scores
            ]

            existing = await self._evaluation_repo.get_by_meeting_and_users(
                meeting_id=meeting_id,
                reviewer_id=reviewer_id,
                target_user_id=resolved_target_id,
            )
            if existing is not None:
                existing.scores = score_items
                existing.feedback_text = data.feedback_text
                existing.is_anonymous = data.is_anonymous
                existing.calculate_average()
                existing.updated_at = now
                saved = await self._evaluation_repo.save(existing)
            else:
                evaluation = MeetingEvaluation(
                    meeting_id=meeting_id,
                    reviewer_id=reviewer_id,
                    target_user_id=resolved_target_id,
                    evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
                    is_anonymous=data.is_anonymous,
                    scores=score_items,
                    feedback_text=data.feedback_text,
                    created_at=now,
                    updated_at=now,
                )
                evaluation.calculate_average()
                saved = await self._evaluation_repo.save(evaluation)
            await self._uow.commit()

        users = await load_users(
            self._user_query, {reviewer_id, resolved_target_id}
        )
        return EvaluationResponse.from_domain(
            saved, current_user_id=reviewer_id, users=users
        )

    @staticmethod
    def _resolve_target_trainer_id(meeting, reviewer_id: int, target_user_id: int | None) -> int:
        trainers = meeting.trainers
        if not trainers:
            raise ValidationDomainError(
                "Buổi học này không có Trainer phụ trách để đánh giá"
            )
        if target_user_id is not None and reviewer_id == target_user_id:
            raise ValidationDomainError("Không thể tự đánh giá chính mình")
        if target_user_id is not None:
            if not meeting.is_trainer(target_user_id):
                raise ValidationDomainError(
                    "Người được đánh giá không phải là Trainer của buổi học này"
                )
            resolved = target_user_id
        elif len(trainers) == 1:
            resolved = trainers[0].user_id
        else:
            raise ValidationDomainError(
                "Buổi học có nhiều Trainer phụ trách, vui lòng chỉ định Trainer cần đánh giá"
            )
        if reviewer_id == resolved:
            raise ValidationDomainError("Không thể tự đánh giá chính mình")
        return resolved


__all__ = ["SubmitTraineeEvaluationCommandHandler"]
