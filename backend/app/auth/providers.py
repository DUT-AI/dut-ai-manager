"""Dishka provider for the ``auth`` module (Tier 3)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.application.commands import (
    AuthenticateCommandHandler,
    AuthenticateZaloPhoneCommandHandler,
    ChangePasswordCommandHandler,
    CreateAccountCommandHandler,
    ForgotPasswordCommandHandler,
    RefreshTokenCommandHandler,
)
from app.auth.application.event_handlers import (
    OnAccountCreatedNotificationHandler,
    OnPasswordResetNotificationHandler,
    OnUserRegisteredHandler,
)
from app.auth.application.ports import AccountRepositoryPort
from app.auth.application.queries import GetMeQueryHandler
from app.auth.contracts import TokenVerifierPort
from app.auth.domain.service import AuthService
from app.auth.infrastructure.repository import AsyncAccountRepository
from app.auth.infrastructure.token_verifier import JwtTokenVerifierAdapter
from app.rbac.contracts import RbacAssignmentPort, RbacQueryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.email_service import EmailService
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.user.contracts import UserQueryPort


class AuthProvider(Provider):
    """Wires auth repositories, token verifier, handlers and outbox consumers."""

    @provide(scope=Scope.APP)
    def auth_service(self) -> AuthService:
        return AuthService()

    @provide(scope=Scope.REQUEST)
    def account_repository(self, session: AsyncSession) -> AsyncAccountRepository:
        return AsyncAccountRepository(session)

    @provide(scope=Scope.REQUEST)
    def account_repository_port(
        self, repository: AsyncAccountRepository
    ) -> AccountRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def jwt_token_verifier(
        self, user_query: UserQueryPort, rbac_query: RbacQueryPort
    ) -> JwtTokenVerifierAdapter:
        return JwtTokenVerifierAdapter(user_query, rbac_query)

    @provide(scope=Scope.REQUEST)
    def token_verifier_port(
        self, verifier: JwtTokenVerifierAdapter
    ) -> TokenVerifierPort:
        return verifier

    @provide(scope=Scope.REQUEST)
    def authenticate_handler(
        self,
        account_repository: AccountRepositoryPort,
        user_query: UserQueryPort,
        rbac_query: RbacQueryPort,
    ) -> AuthenticateCommandHandler:
        return AuthenticateCommandHandler(
            account_repository, user_query, rbac_query
        )

    @provide(scope=Scope.REQUEST)
    def authenticate_zalo_phone_handler(
        self, user_query: UserQueryPort, rbac_query: RbacQueryPort
    ) -> AuthenticateZaloPhoneCommandHandler:
        return AuthenticateZaloPhoneCommandHandler(user_query, rbac_query)

    @provide(scope=Scope.REQUEST)
    def refresh_token_handler(
        self, user_query: UserQueryPort, rbac_query: RbacQueryPort
    ) -> RefreshTokenCommandHandler:
        return RefreshTokenCommandHandler(user_query, rbac_query)

    @provide(scope=Scope.REQUEST)
    def change_password_handler(
        self,
        account_repository: AccountRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> ChangePasswordCommandHandler:
        return ChangePasswordCommandHandler(account_repository, uow)

    @provide(scope=Scope.REQUEST)
    def create_account_handler(
        self,
        account_repository: AccountRepositoryPort,
        uow: AsyncUnitOfWork,
        auth_service: AuthService,
    ) -> CreateAccountCommandHandler:
        return CreateAccountCommandHandler(
            account_repository, uow, auth_service
        )

    @provide(scope=Scope.REQUEST)
    def forgot_password_handler(
        self,
        account_repository: AccountRepositoryPort,
        user_query: UserQueryPort,
        uow: AsyncUnitOfWork,
        auth_service: AuthService,
    ) -> ForgotPasswordCommandHandler:
        return ForgotPasswordCommandHandler(
            account_repository, user_query, uow, auth_service
        )

    @provide(scope=Scope.REQUEST)
    def get_me_handler(
        self, user_query: UserQueryPort, rbac_query: RbacQueryPort
    ) -> GetMeQueryHandler:
        return GetMeQueryHandler(user_query, rbac_query)

    @provide(scope=Scope.REQUEST)
    def on_user_registered_handler(
        self,
        rbac_assignment: RbacAssignmentPort,
        create_account: CreateAccountCommandHandler,
    ) -> OnUserRegisteredHandler:
        return OnUserRegisteredHandler(rbac_assignment, create_account)

    @provide(scope=Scope.REQUEST)
    def on_account_created_handler(
        self,
        dispatcher: AsyncNotificationDispatcher,
        email_service: EmailService,
        user_query: UserQueryPort,
    ) -> OnAccountCreatedNotificationHandler:
        return OnAccountCreatedNotificationHandler(
            dispatcher, email_service, user_query
        )

    @provide(scope=Scope.REQUEST)
    def on_password_reset_requested_handler(
        self,
        dispatcher: AsyncNotificationDispatcher,
        email_service: EmailService,
        user_query: UserQueryPort,
    ) -> OnPasswordResetNotificationHandler:
        return OnPasswordResetNotificationHandler(
            dispatcher, email_service, user_query
        )


__all__ = ["AuthProvider"]
