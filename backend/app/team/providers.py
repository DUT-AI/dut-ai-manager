"""Dishka provider for the ``team`` module (Tier 2)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.application.commands import (
    CreateTeamCommandHandler,
    DeleteTeamCommandHandler,
    UpdateTeamCommandHandler,
)
from app.team.application.ports import TeamReadPort, TeamRepositoryPort
from app.team.application.queries import (
    GetTeamByIdQueryHandler,
    ListTeamOptionsQueryHandler,
    ListTeamsQueryHandler,
)
from app.team.contracts import TeamQueryPort
from app.team.infrastructure.query_port import (
    SqlTeamQueryPort,
    SqlTeamReadPort,
)
from app.team.infrastructure.repository import AsyncTeamRepository
from app.user.contracts import UserQueryPort


class TeamProvider(Provider):
    """Wires team repositories, read/query ports and CQRS handlers."""

    @provide(scope=Scope.REQUEST)
    def team_repository(self, session: AsyncSession) -> AsyncTeamRepository:
        return AsyncTeamRepository(session)

    @provide(scope=Scope.REQUEST)
    def team_repository_port(
        self, repository: AsyncTeamRepository
    ) -> TeamRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_team_read_port(self, session: AsyncSession) -> SqlTeamReadPort:
        return SqlTeamReadPort(session)

    @provide(scope=Scope.REQUEST)
    def team_read_port(self, port: SqlTeamReadPort) -> TeamReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def sql_team_query_port(self, session: AsyncSession) -> SqlTeamQueryPort:
        return SqlTeamQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def team_query_port(self, port: SqlTeamQueryPort) -> TeamQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def create_team_handler(
        self,
        repository: TeamRepositoryPort,
        user_query: UserQueryPort,
        uow: AsyncUnitOfWork,
    ) -> CreateTeamCommandHandler:
        return CreateTeamCommandHandler(repository, user_query, uow)

    @provide(scope=Scope.REQUEST)
    def update_team_handler(
        self,
        repository: TeamRepositoryPort,
        user_query: UserQueryPort,
        uow: AsyncUnitOfWork,
    ) -> UpdateTeamCommandHandler:
        return UpdateTeamCommandHandler(repository, user_query, uow)

    @provide(scope=Scope.REQUEST)
    def delete_team_handler(
        self, repository: TeamRepositoryPort, uow: AsyncUnitOfWork
    ) -> DeleteTeamCommandHandler:
        return DeleteTeamCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def list_teams_handler(
        self, read_port: TeamReadPort, user_query: UserQueryPort
    ) -> ListTeamsQueryHandler:
        return ListTeamsQueryHandler(read_port, user_query)

    @provide(scope=Scope.REQUEST)
    def get_team_handler(
        self, read_port: TeamReadPort, user_query: UserQueryPort
    ) -> GetTeamByIdQueryHandler:
        return GetTeamByIdQueryHandler(read_port, user_query)

    @provide(scope=Scope.REQUEST)
    def list_team_options_handler(
        self, read_port: TeamReadPort
    ) -> ListTeamOptionsQueryHandler:
        return ListTeamOptionsQueryHandler(read_port)


__all__ = ["TeamProvider"]
