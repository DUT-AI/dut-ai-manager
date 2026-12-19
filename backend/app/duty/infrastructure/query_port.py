"""SQL projection implementing the public ``DutyQueryPort`` contract."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.duty.contracts import DutyQueryPort, DutyScheduleSummaryDto
from app.duty.infrastructure.repository import AsyncDutyRepository
from app.shared.domain.exceptions import ForbiddenError
from app.team.contracts import TeamQueryPort


class SqlDutyQueryPort(DutyQueryPort):
    def __init__(
        self, session: AsyncSession, team_query: TeamQueryPort
    ) -> None:
        self._repository = AsyncDutyRepository(session)
        self._team_query = team_query

    async def _to_summaries(self, duties: list) -> list[DutyScheduleSummaryDto]:
        all_team_ids: set[int] = set()
        for duty in duties:
            all_team_ids.update(duty.team_ids)
        teams = (
            await self._team_query.get_teams_by_ids(sorted(all_team_ids))
            if all_team_ids
            else {}
        )
        result: list[DutyScheduleSummaryDto] = []
        for duty in duties:
            if duty.id is None:
                continue
            team_names = tuple(
                teams[tid].team_name if tid in teams else f"Team {tid}"
                for tid in duty.team_ids
            )
            responsible = tuple(
                duty.responsible_ids
                or [
                    item.assignee_id
                    for item in duty.checklist
                    if item.assignee_id is not None
                ]
            )
            result.append(
                DutyScheduleSummaryDto(
                    id=duty.id,
                    meeting_id=duty.meeting_id,
                    team_names=team_names,
                    responsible_user_ids=tuple(dict.fromkeys(responsible)),
                    status=duty.status.value,
                    duty_date=duty.duty_date,
                )
            )
        return result

    async def get_active_duties_by_meeting(
        self, meeting_id: int
    ) -> list[DutyScheduleSummaryDto]:
        duties = await self._repository.list_active_by_meeting(meeting_id)
        return await self._to_summaries(duties)

    async def list_duties_for_actor(
        self, principal: AuthPrincipal, user_id: int | None = None
    ) -> list[DutyScheduleSummaryDto]:
        roles_lower = {role.lower() for role in principal.role_names}
        is_admin = bool(roles_lower & {"admin", "superadmin", "hr", "leader"})
        actor_id = principal.id
        if user_id is not None and user_id != actor_id and not is_admin:
            raise ForbiddenError(
                "Bạn không có quyền xem lịch trực của người dùng khác"
            )
        if is_admin and user_id is None:
            duties = await self._repository.list_all_duties()
            return await self._to_summaries(duties)
        target_id = user_id if user_id is not None else actor_id
        if target_id is None:
            raise ForbiddenError("Không xác định được người dùng hiện tại")
        team_ids = set(await self._team_query.get_user_team_ids(target_id))
        duties = await self._repository.list_all_duties()
        matched = []
        for duty in duties:
            assigned = target_id in duty.responsible_ids or any(
                item.assignee_id == target_id for item in duty.checklist
            )
            if assigned or (team_ids & set(duty.team_ids)):
                matched.append(duty)
        return await self._to_summaries(matched)


__all__ = ["SqlDutyQueryPort"]
