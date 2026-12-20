"""Dishka provider for the isolated ``user`` module (Tier 1)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.minio_service import MinioService
from app.user.application.commands import (
    CreateUserCommandHandler,
    DeactivateUserCommandHandler,
    ImportUsersCommandHandler,
    UpdateAvatarCommandHandler,
    UpdateMeCommandHandler,
    UpdateUserCommandHandler,
)
from app.user.application.ports import (
    AvatarStoragePort,
    UserReadPort,
    UserRepositoryPort,
)
from app.user.application.queries import (
    GetUserByIdQueryHandler,
    ListUserOptionsQueryHandler,
    ListUsersQueryHandler,
)
from app.user.application.user_import_parser import UserImportParser
from app.user.contracts import (
    UserMonthlyStatsPort,
    UserQueryPort,
    UserRoleAssignmentPort,
    UserZaloLinkPort,
)
from app.user.infrastructure.avatar_storage import MinioAvatarStorageAdapter
from app.user.infrastructure.monthly_stats_port import SqlUserMonthlyStatsPort
from app.user.infrastructure.monthly_stats_repository import MonthlyUserStatsRepository
from app.user.infrastructure.query_port import SqlUserQueryPort
from app.user.infrastructure.repository import AsyncUserRepository
from app.user.infrastructure.zalo_link_port import SqlUserZaloLinkPort


class UserProvider(Provider):
    """Wires user repositories, projections, and CQRS handlers."""

    @provide(scope=Scope.REQUEST)
    def user_repository(self, session: AsyncSession) -> AsyncUserRepository:
        return AsyncUserRepository(session)

    @provide(scope=Scope.REQUEST)
    def user_repository_port(
        self, repository: AsyncUserRepository
    ) -> UserRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_user_query_port(self, session: AsyncSession) -> SqlUserQueryPort:
        return SqlUserQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def user_read_port(self, port: SqlUserQueryPort) -> UserReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def user_query_port(self, port: SqlUserQueryPort) -> UserQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def monthly_stats_repository(
        self, session: AsyncSession
    ) -> MonthlyUserStatsRepository:
        return MonthlyUserStatsRepository(session)

    @provide(scope=Scope.REQUEST)
    def sql_user_monthly_stats_port(
        self, session: AsyncSession
    ) -> SqlUserMonthlyStatsPort:
        return SqlUserMonthlyStatsPort(session)

    @provide(scope=Scope.REQUEST)
    def user_monthly_stats_port(
        self, port: SqlUserMonthlyStatsPort
    ) -> UserMonthlyStatsPort:
        return port

    @provide(scope=Scope.REQUEST)
    def sql_user_zalo_link_port(
        self, session: AsyncSession
    ) -> SqlUserZaloLinkPort:
        return SqlUserZaloLinkPort(session)

    @provide(scope=Scope.REQUEST)
    def user_zalo_link_port(
        self, port: SqlUserZaloLinkPort
    ) -> UserZaloLinkPort:
        return port

    @provide(scope=Scope.REQUEST)
    def avatar_storage(self, minio: MinioService) -> AvatarStoragePort:
        return MinioAvatarStorageAdapter(minio)

    @provide(scope=Scope.REQUEST)
    def user_import_parser(self) -> UserImportParser:
        return UserImportParser()

    @provide(scope=Scope.REQUEST)
    def create_user_handler(
        self,
        repository: UserRepositoryPort,
        uow: AsyncUnitOfWork,
        role_assignment: UserRoleAssignmentPort,
        read_port: UserReadPort,
    ) -> CreateUserCommandHandler:
        return CreateUserCommandHandler(
            repository, uow, role_assignment, read_port
        )

    @provide(scope=Scope.REQUEST)
    def update_user_handler(
        self,
        repository: UserRepositoryPort,
        uow: AsyncUnitOfWork,
        role_assignment: UserRoleAssignmentPort,
        read_port: UserReadPort,
    ) -> UpdateUserCommandHandler:
        return UpdateUserCommandHandler(
            repository, uow, role_assignment, read_port
        )

    @provide(scope=Scope.REQUEST)
    def update_me_handler(self, repository: UserRepositoryPort, uow: AsyncUnitOfWork) -> UpdateMeCommandHandler:
        return UpdateMeCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def update_avatar_handler(
        self,
        repository: UserRepositoryPort,
        storage: AvatarStoragePort,
        uow: AsyncUnitOfWork,
    ) -> UpdateAvatarCommandHandler:
        return UpdateAvatarCommandHandler(repository, storage, uow)

    @provide(scope=Scope.REQUEST)
    def deactivate_user_handler(
        self, repository: UserRepositoryPort, uow: AsyncUnitOfWork
    ) -> DeactivateUserCommandHandler:
        return DeactivateUserCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def import_users_handler(
        self,
        repository: UserRepositoryPort,
        uow: AsyncUnitOfWork,
        parser: UserImportParser,
    ) -> ImportUsersCommandHandler:
        return ImportUsersCommandHandler(repository, uow, parser)

    @provide(scope=Scope.REQUEST)
    def list_users_handler(self, read_port: UserReadPort) -> ListUsersQueryHandler:
        return ListUsersQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_user_by_id_handler(self, read_port: UserReadPort) -> GetUserByIdQueryHandler:
        return GetUserByIdQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def list_user_options_handler(
        self, read_port: UserReadPort
    ) -> ListUserOptionsQueryHandler:
        return ListUserOptionsQueryHandler(read_port)


__all__ = ["UserProvider"]
