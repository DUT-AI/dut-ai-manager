"""Dishka provider for the ``rbac`` module (Tier 2)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.rbac.application.commands import (
    AssignPermissionToRoleCommandHandler,
    CreatePermissionCommandHandler,
    CreateRoleApiKeyCommandHandler,
    CreateRoleCommandHandler,
    DeletePermissionCommandHandler,
    DeleteRoleCommandHandler,
    RemovePermissionFromRoleCommandHandler,
    RevokeRoleApiKeyCommandHandler,
    SetUserRolesCommandHandler,
    UpdatePermissionCommandHandler,
    UpdateRoleCommandHandler,
)
from app.rbac.application.ports import (
    PermissionRepositoryPort,
    RbacReadPort,
    RoleApiKeyRepositoryPort,
    RoleRepositoryPort,
)
from app.rbac.application.queries import (
    GetRoleByIdQueryHandler,
    GetUserRolesQueryHandler,
    ListPermissionsQueryHandler,
    ListRoleApiKeysQueryHandler,
    ListRolesQueryHandler,
)
from app.rbac.contracts import RbacAssignmentPort, RbacQueryPort
from app.rbac.infrastructure.ports_impl import (
    SqlRbacAssignmentPort,
    SqlRbacQueryPort,
    SqlRbacReadPort,
)
from app.rbac.infrastructure.repository import (
    AsyncPermissionRepository,
    AsyncRoleApiKeyRepository,
    AsyncRoleRepository,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class RbacProvider(Provider):
    """Wires RBAC repositories, query ports and CQRS handlers."""

    @provide(scope=Scope.REQUEST)
    def role_repository(self, session: AsyncSession) -> AsyncRoleRepository:
        return AsyncRoleRepository(session)

    @provide(scope=Scope.REQUEST)
    def role_repository_port(self, repository: AsyncRoleRepository) -> RoleRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def permission_repository(self, session: AsyncSession) -> AsyncPermissionRepository:
        return AsyncPermissionRepository(session)

    @provide(scope=Scope.REQUEST)
    def permission_repository_port(
        self, repository: AsyncPermissionRepository
    ) -> PermissionRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def role_api_key_repository(
        self, session: AsyncSession
    ) -> AsyncRoleApiKeyRepository:
        return AsyncRoleApiKeyRepository(session)

    @provide(scope=Scope.REQUEST)
    def role_api_key_repository_port(
        self, repository: AsyncRoleApiKeyRepository
    ) -> RoleApiKeyRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_rbac_read_port(self, session: AsyncSession) -> SqlRbacReadPort:
        return SqlRbacReadPort(session)

    @provide(scope=Scope.REQUEST)
    def rbac_read_port(self, port: SqlRbacReadPort) -> RbacReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def sql_rbac_query_port(self, session: AsyncSession) -> SqlRbacQueryPort:
        return SqlRbacQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def rbac_query_port(self, port: SqlRbacQueryPort) -> RbacQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def sql_rbac_assignment_port(self, session: AsyncSession) -> SqlRbacAssignmentPort:
        return SqlRbacAssignmentPort(session)

    @provide(scope=Scope.REQUEST)
    def rbac_assignment_port(self, port: SqlRbacAssignmentPort) -> RbacAssignmentPort:
        return port

    @provide(scope=Scope.REQUEST)
    def create_role_handler(
        self, repository: RoleRepositoryPort, uow: AsyncUnitOfWork
    ) -> CreateRoleCommandHandler:
        return CreateRoleCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def update_role_handler(
        self,
        repository: RoleRepositoryPort,
        read_port: RbacReadPort,
        uow: AsyncUnitOfWork,
    ) -> UpdateRoleCommandHandler:
        return UpdateRoleCommandHandler(repository, read_port, uow)

    @provide(scope=Scope.REQUEST)
    def delete_role_handler(
        self, repository: RoleRepositoryPort, uow: AsyncUnitOfWork
    ) -> DeleteRoleCommandHandler:
        return DeleteRoleCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def create_permission_handler(
        self, repository: PermissionRepositoryPort, uow: AsyncUnitOfWork
    ) -> CreatePermissionCommandHandler:
        return CreatePermissionCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def update_permission_handler(
        self, repository: PermissionRepositoryPort, uow: AsyncUnitOfWork
    ) -> UpdatePermissionCommandHandler:
        return UpdatePermissionCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def delete_permission_handler(
        self, repository: PermissionRepositoryPort, uow: AsyncUnitOfWork
    ) -> DeletePermissionCommandHandler:
        return DeletePermissionCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def assign_permission_handler(
        self,
        role_repository: RoleRepositoryPort,
        permission_repository: PermissionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> AssignPermissionToRoleCommandHandler:
        return AssignPermissionToRoleCommandHandler(
            role_repository, permission_repository, uow
        )

    @provide(scope=Scope.REQUEST)
    def remove_permission_handler(
        self, repository: RoleRepositoryPort, uow: AsyncUnitOfWork
    ) -> RemovePermissionFromRoleCommandHandler:
        return RemovePermissionFromRoleCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def set_user_roles_handler(
        self, assignment_port: RbacAssignmentPort
    ) -> SetUserRolesCommandHandler:
        return SetUserRolesCommandHandler(assignment_port)

    @provide(scope=Scope.REQUEST)
    def create_api_key_handler(
        self,
        api_key_repository: RoleApiKeyRepositoryPort,
        role_repository: RoleRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> CreateRoleApiKeyCommandHandler:
        return CreateRoleApiKeyCommandHandler(
            api_key_repository, role_repository, uow
        )

    @provide(scope=Scope.REQUEST)
    def revoke_api_key_handler(
        self, repository: RoleApiKeyRepositoryPort, uow: AsyncUnitOfWork
    ) -> RevokeRoleApiKeyCommandHandler:
        return RevokeRoleApiKeyCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def list_roles_handler(self, read_port: RbacReadPort) -> ListRolesQueryHandler:
        return ListRolesQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_role_handler(self, read_port: RbacReadPort) -> GetRoleByIdQueryHandler:
        return GetRoleByIdQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def list_permissions_handler(
        self, read_port: RbacReadPort
    ) -> ListPermissionsQueryHandler:
        return ListPermissionsQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_user_roles_handler(
        self, read_port: RbacReadPort
    ) -> GetUserRolesQueryHandler:
        return GetUserRolesQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def list_role_api_keys_handler(
        self, read_port: RbacReadPort
    ) -> ListRoleApiKeysQueryHandler:
        return ListRoleApiKeysQueryHandler(read_port)


__all__ = ["RbacProvider"]
