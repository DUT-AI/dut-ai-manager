"""GetMyEvaluationResultQueryHandler — trainee views received evaluation."""

from __future__ import annotations

from app.meeting.application.ports import (
    MeetingEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.application.support import load_users
from app.meeting.domain.value_objects import EvaluationType
from app.meeting.schemas import EvaluationResponse
from app.shared.domain.exceptions import EntityNotFoundError, ForbiddenError
from app.user.contracts import UserQueryPort


class GetMyEvaluationResultQueryHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._evaluation_repo = evaluation_repo
        self._user_query = user_query

    async def execute(
        self, meeting_id: int, current_user_id: int
    ) -> EvaluationResponse | None:
        meeting = await self._meeting_repo.get_by_id(meeting_id)
        if meeting is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
            )
        if not meeting.enable_evaluation:
            return None

        trainee_evals = await self._evaluation_repo.get_by_meeting(
            meeting_id=meeting_id,
            evaluation_type=EvaluationType.TRAINEE_TO_TRAINER.value,
        )
        has_evaluated = any(
            e.reviewer_id == current_user_id for e in trainee_evals
        )
        if not has_evaluated:
            raise ForbiddenError(
                "Bạn cần hoàn thành đánh giá Trainer trước khi xem kết quả đánh giá của mình"
            )

        received = await self._evaluation_repo.get_for_user_in_meeting(
            meeting_id=meeting_id, target_user_id=current_user_id
        )
        trainer_eval = next(
            (
                e
                for e in received
                if e.evaluation_type == EvaluationType.TRAINER_TO_TRAINEE
            ),
            None,
        )
        if trainer_eval is None:
            return None
        users = await load_users(
            self._user_query,
            {trainer_eval.reviewer_id, trainer_eval.target_user_id},
        )
        return EvaluationResponse.from_domain(
            trainer_eval, current_user_id=current_user_id, users=users
        )


__all__ = ["GetMyEvaluationResultQueryHandler"]
