"""CreateDutyCommandHandler — schedules a cleaning duty via aggregate root."""

from __future__ import annotations

from app.duty.application.dtos import DutyCreate, DutyResponse
from app.duty.application.mappers import (
    enrich_duty,
    validate_responsible_ids,
    validate_team_ids,
)
from app.duty.application.ports import DutyRepositoryPort
from app.duty.domain.entity import CleaningDuty
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class CreateDutyCommandHandler:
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

    async def execute(self, data: DutyCreate) -> DutyResponse:
        await validate_team_ids(data.team_ids, self._team_query)
        await validate_responsible_ids(data.responsible_ids, self._user_query)
        if data.meeting_id is not None:
            meeting = await self._meeting_query.get_meeting_summary(
                data.meeting_id
            )
            if meeting is None:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi họp",
                    details={"meeting_id": data.meeting_id},
                )
        duty = CleaningDuty.schedule(
            duty_date=data.duty_date,
            team_ids=data.team_ids,
            start_time=data.start_time,
            end_time=data.end_time,
            meeting_id=data.meeting_id,
            responsible_ids=data.responsible_ids,
            random_round=data.random_round,
            checklist=data.checklist,
            note=data.note,
        )
        async with self._uow:
            saved = await self._duty_repo.add(duty)
            assert saved.id is not None
            self._uow.track(duty, aggregate_type="duty")
            await self._uow.commit()
        return await enrich_duty(
            saved,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )


__all__ = ["CreateDutyCommandHandler"]
