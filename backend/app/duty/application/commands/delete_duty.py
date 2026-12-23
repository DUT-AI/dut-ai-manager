"""Delete/restore duty command handlers."""

from __future__ import annotations

from app.duty.application.dtos import DutyResponse
from app.duty.application.mappers import enrich_duty
from app.duty.application.ports import DutyRepositoryPort
from app.duty.domain.entity import DutyStatus
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class DeleteDutyCommandHandler:
    def __init__(
        self, duty_repo: DutyRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._duty_repo = duty_repo
        self._uow = uow

    async def execute(self, duty_id: int) -> bool:
        async with self._uow:
            duty = await self._duty_repo.get_by_id(duty_id)
            if duty is None:
                raise EntityNotFoundError(
                    "Ca trực nhật không tồn tại", details={"duty_id": duty_id}
                )
            duty.mark_cancelled()
            await self._duty_repo.update(duty)
            await self._uow.commit()
            return True


class RestoreDutyCommandHandler:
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

    async def execute(self, duty_id: int) -> DutyResponse:
        async with self._uow:
            duty = await self._duty_repo.get_by_id(duty_id)
            if duty is None:
                raise EntityNotFoundError(
                    "Ca trực nhật không tồn tại", details={"duty_id": duty_id}
                )
            if duty.status != DutyStatus.CANCELLED:
                raise ValidationDomainError(
                    "Chỉ có thể hồi phục ca trực nhật đang ở trạng thái CANCELLED."
                )
            duty.reopen()
            self._uow.track(duty, aggregate_type="duty")
            saved = await self._duty_repo.update(duty)
            await self._uow.commit()
        return await enrich_duty(
            saved,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )


__all__ = ["DeleteDutyCommandHandler", "RestoreDutyCommandHandler"]
