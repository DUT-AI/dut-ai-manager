"""RejectDutyCommandHandler — admin rejects submitted evidence with reason."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.principal import AuthPrincipal
from app.duty.application.dtos import DutyResponse
from app.duty.application.mappers import enrich_duty
from app.duty.application.ports import DutyRepositoryPort
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class RejectDutyCommandHandler:
    def __init__(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> None:
        self._duty_repo = duty_repo
        self._uow = uow
        self._team_query = team_query
        self._user_query = user_query
        self._meeting_query = meeting_query

    async def execute(
        self, duty_id: int, reason: str, actor: AuthPrincipal
    ) -> DutyResponse:
        async with self._uow:
            duty = await self._duty_repo.get_by_id(duty_id)
            if duty is None:
                raise EntityNotFoundError(
                    "Ca trực nhật không tồn tại", details={"duty_id": duty_id}
                )
            duty.reject(actor.user_id, reason, rejected_at=datetime.now(UTC))
            saved = await self._duty_repo.update(duty)
            await self._uow.commit()
        return await enrich_duty(
            saved,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )


__all__ = ["RejectDutyCommandHandler"]
