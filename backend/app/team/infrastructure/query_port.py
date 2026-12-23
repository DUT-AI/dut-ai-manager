"""Async SQL projections for team reads and the public ``TeamQueryPort``."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.team.application.dtos import TeamOptionDto
from app.team.application.ports import TeamReadPort
from app.team.contracts import TeamQueryPort, TeamSummaryDto
from app.team.domain.entity import Team
from app.team.infrastructure.model import TeamMemberModel, TeamModel


async def _member_ids(session: AsyncSession, team_id: int) -> set[int]:
    rows = await session.scalars(
        select(TeamMemberModel.user_id).where(TeamMemberModel.team_id == team_id)
    )
    return set(rows.all())


class SqlTeamReadPort(TeamReadPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_team(self, team_id: int) -> Team | None:
        model = await self._session.get(TeamModel, team_id)
        if model is None:
            return None
        return Team(
            id=model.id,
            team_name=model.team_name,
            member_ids=await _member_ids(self._session, team_id),
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def list_teams(
        self, *, page: int, page_size: int
    ) -> tuple[list[Team], int]:
        total = await self._session.scalar(select(func.count(TeamModel.id))) or 0
        offset = (page - 1) * page_size
        models = (
            await self._session.scalars(
                select(TeamModel)
                .order_by(TeamModel.id.desc())
                .offset(offset)
                .limit(page_size)
            )
        ).all()
        teams: list[Team] = []
        for model in models:
            teams.append(
                Team(
                    id=model.id,
                    team_name=model.team_name,
                    member_ids=await _member_ids(self._session, model.id),
                    created_at=model.created_at,
                    updated_at=model.updated_at,
                )
            )
        return teams, int(total)

    async def list_options(self) -> list[TeamOptionDto]:
        rows = (
            await self._session.execute(
                select(TeamModel.id, TeamModel.team_name).order_by(
                    TeamModel.team_name.asc()
                )
            )
        ).all()
        return [TeamOptionDto(id=row.id, name=row.team_name) for row in rows]


class SqlTeamQueryPort(TeamQueryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_team(self, team_id: int) -> TeamSummaryDto | None:
        model = await self._session.get(TeamModel, team_id)
        if model is None:
            return None
        return TeamSummaryDto(
            id=model.id,
            team_name=model.team_name,
            leader_id=None,
            member_ids=tuple(sorted(await _member_ids(self._session, team_id))),
        )

    async def get_teams_by_ids(
        self, team_ids: Sequence[int]
    ) -> dict[int, TeamSummaryDto]:
        ids = list(dict.fromkeys(team_ids))
        if not ids:
            return {}
        models = (
            await self._session.scalars(
                select(TeamModel).where(TeamModel.id.in_(ids))
            )
        ).all()
        result: dict[int, TeamSummaryDto] = {}
        for model in models:
            result[model.id] = TeamSummaryDto(
                id=model.id,
                team_name=model.team_name,
                leader_id=None,
                member_ids=tuple(
                    sorted(await _member_ids(self._session, model.id))
                ),
            )
        return result

    async def get_user_team_ids(self, user_id: int) -> list[int]:
        rows = await self._session.scalars(
            select(TeamMemberModel.team_id)
            .where(TeamMemberModel.user_id == user_id)
            .order_by(TeamMemberModel.team_id.asc())
        )
        return list(rows.all())


__all__ = ["SqlTeamQueryPort", "SqlTeamReadPort"]
