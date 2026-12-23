"""ToggleDutyScheduleCommandHandler — enable/disable a duty schedule."""

from __future__ import annotations

from app.duty.application.dtos import DutyResponse, ToggleDutyScheduleRequest
from app.duty.application.mappers import (
    enrich_duty,
    validate_responsible_ids,
    validate_team_ids,
)
from app.duty.application.ports import DutyRepositoryPort
from app.duty.domain.entity import CleaningDuty, DutyStatus
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class ToggleDutyScheduleCommandHandler:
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
        self, data: ToggleDutyScheduleRequest
    ) -> DutyResponse | None:
        team_ids = list(data.team_ids)
        async with self._uow:
            existing = (
                await self._duty_repo.get_by_date_and_team(
                    data.duty_date, team_ids
                )
                if team_ids
                else None
            )
            if not data.enabled:
                if existing is not None and existing.id is not None:
                    existing.mark_cancelled()
                    await self._duty_repo.update(existing)
                await self._uow.commit()
                return None

            if team_ids:
                await validate_team_ids(team_ids, self._team_query)
            if data.responsible_ids is not None:
                await validate_responsible_ids(
                    data.responsible_ids, self._user_query
                )
            if data.meeting_id is not None:
                meeting = await self._meeting_query.get_meeting_summary(
                    data.meeting_id
                )
                if meeting is None:
                    raise EntityNotFoundError(
                        "Không tìm thấy buổi họp",
                        details={"meeting_id": data.meeting_id},
                    )
            if existing is not None and existing.status in (
                DutyStatus.CANCELLED,
                DutyStatus.PENDING,
            ):
                existing.reopen(
                    start_time=data.start_time,
                    end_time=data.end_time,
                    meeting_id=data.meeting_id,
                    checklist=data.checklist,
                    note=data.note,
                    responsible_ids=data.responsible_ids,
                    random_round=data.random_round,
                )
                self._uow.track(existing, aggregate_type="duty")
                saved = await self._duty_repo.update(existing)
            elif existing is not None:
                saved = existing
            else:
                duty = CleaningDuty.schedule(
                    duty_date=data.duty_date,
                    team_ids=team_ids,
                    start_time=data.start_time,
                    end_time=data.end_time,
                    meeting_id=data.meeting_id,
                    responsible_ids=data.responsible_ids or [],
                    random_round=data.random_round or 1,
                    checklist=data.checklist,
                    note=data.note,
                )
                saved = await self._duty_repo.add(duty)
                self._uow.track(duty, aggregate_type="duty")
            await self._uow.commit()
        return await enrich_duty(
            saved,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )


__all__ = ["ToggleDutyScheduleCommandHandler"]
