"""Async write repository for the ``team`` aggregate."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.team.application.ports import TeamRepositoryPort
from app.team.domain.entity import Team
from app.team.infrastructure.model import TeamMemberModel, TeamModel


class AsyncTeamRepository(TeamRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, team: Team) -> Team:
        model = TeamModel.from_entity(team)
        self._session.add(model)
        await self._session.flush()
        team.id = model.id
        team.created_at = model.created_at
        team.updated_at = model.updated_at
        for user_id in sorted(team.member_ids):
            self._session.add(TeamMemberModel(team_id=model.id, user_id=user_id))
        await self._session.flush()
        return team

    async def update(self, team: Team) -> Team:
        if team.id is None:
            return team
        model = await self._session.get(TeamModel, team.id)
        if model is None:
            return team
        model.team_name = team.team_name
        desired_ids = set(team.member_ids)
        existing = {member.user_id: member for member in model.team_members}
        for user_id, member in existing.items():
            if user_id not in desired_ids:
                model.team_members.remove(member)
        for user_id in sorted(desired_ids - set(existing)):
            model.team_members.append(TeamMemberModel(user_id=user_id))
        await self._session.flush()
        team.updated_at = model.updated_at
        return team

    async def delete(self, team_id: int) -> bool:
        model = await self._session.get(TeamModel, team_id)
        if model is None:
            return False
        await self._session.delete(model)
        await self._session.flush()
        return True

    async def get_by_id(self, team_id: int) -> Team | None:
        model = await self._session.get(TeamModel, team_id)
        return model.to_entity() if model is not None else None

    async def get_by_name(self, team_name: str) -> Team | None:
        model = (
            await self._session.scalars(
                select(TeamModel).where(TeamModel.team_name == team_name)
            )
        ).first()
        return model.to_entity() if model is not None else None


__all__ = ["AsyncTeamRepository"]
