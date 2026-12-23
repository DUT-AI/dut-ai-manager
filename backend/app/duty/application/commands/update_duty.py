"""UpdateDutyCommandHandler — admin edits to a cleaning duty."""

from __future__ import annotations

from app.duty.application.dtos import DutyResponse, DutyUpdate
from app.duty.application.mappers import (
    enrich_duty,
    validate_responsible_ids,
    validate_team_ids,
)
from app.duty.application.ports import DutyRepositoryPort
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class UpdateDutyCommandHandler:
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

    async def execute(self, duty_id: int, data: DutyUpdate) -> DutyResponse:
        from app.shared.domain.exceptions import EntityNotFoundError

        async with self._uow:
            duty = await self._duty_repo.get_by_id(duty_id)
            if duty is None:
                raise EntityNotFoundError(
                    "Ca trực nhật không tồn tại", details={"duty_id": duty_id}
                )
            if data.team_ids is not None:
                await validate_team_ids(data.team_ids, self._team_query)
            if data.responsible_ids is not None:
                await validate_responsible_ids(
                    data.responsible_ids, self._user_query
                )
            checklist = data.checklist
            if checklist is not None:
                assignee_ids = [
                    item.assignee_id
                    for item in checklist
                    if item.assignee_id is not None
                ]
                if assignee_ids:
                    duty.responsible_ids = list(dict.fromkeys(assignee_ids))
                elif not checklist:
                    duty.responsible_ids = []
            duty.apply_update(
                duty_date=data.duty_date,
                start_time=data.start_time,
                end_time=data.end_time,
                team_ids=data.team_ids,
                meeting_id=data.meeting_id,
                checklist=checklist,
                note=data.note,
                responsible_ids=data.responsible_ids,
                random_round=data.random_round,
            )
            saved = await self._duty_repo.update(duty)
            await self._uow.commit()
        return await enrich_duty(
            saved,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )


__all__ = ["UpdateDutyCommandHandler"]
