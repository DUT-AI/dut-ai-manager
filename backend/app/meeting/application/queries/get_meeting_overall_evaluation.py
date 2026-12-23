"""GetMeetingOverallEvaluationQueryHandler — overall evaluation lookup."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.meeting.application.ports import (
    MeetingOverallEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.application.support import load_users
from app.meeting.domain.policy import MeetingAuthorizationPolicy
from app.meeting.schemas import MeetingOverallEvaluationResponse
from app.shared.domain.exceptions import EntityNotFoundError, ForbiddenError
from app.user.contracts import UserQueryPort


class GetMeetingOverallEvaluationQueryHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._overall_eval_repo = overall_eval_repo
        self._user_query = user_query

    async def execute(
        self, meeting_id: int, actor: AuthPrincipal | None = None
    ) -> MeetingOverallEvaluationResponse | None:
        meeting = await self._meeting_repo.get_by_id(meeting_id)
        if meeting is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
            )
        if actor is not None and not MeetingAuthorizationPolicy.can_view_overall_evaluation(
            actor, meeting
        ):
            raise ForbiddenError(
                "Bạn không có quyền xem đánh giá tổng quan buổi học này"
            )
        overall = await self._overall_eval_repo.get_by_meeting_id(meeting_id)
        if overall is None:
            return None
        users = await load_users(self._user_query, {overall.trainer_id})
        return MeetingOverallEvaluationResponse.from_domain(overall, users)


__all__ = ["GetMeetingOverallEvaluationQueryHandler"]
