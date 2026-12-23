"""GetMySubmittedEvaluationQueryHandler — trainee's own submitted evaluation."""

from __future__ import annotations

from app.meeting.application.ports import (
    MeetingEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.application.support import load_users
from app.meeting.domain.value_objects import EvaluationType
from app.meeting.schemas import EvaluationResponse
from app.shared.domain.exceptions import EntityNotFoundError
from app.user.contracts import UserQueryPort


class GetMySubmittedEvaluationQueryHandler:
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
        my_eval = next(
            (e for e in trainee_evals if e.reviewer_id == current_user_id),
            None,
        )
        if my_eval is None:
            return None

        users = await load_users(
            self._user_query,
            {my_eval.reviewer_id, my_eval.target_user_id},
        )
        return EvaluationResponse.from_domain(
            my_eval, current_user_id=current_user_id, users=users
        )


__all__ = ["GetMySubmittedEvaluationQueryHandler"]
