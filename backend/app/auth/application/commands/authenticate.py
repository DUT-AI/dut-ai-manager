"""AuthenticateCommandHandler — email/password authentication."""

from __future__ import annotations

from app.auth.application.dtos import TokenResponse
from app.auth.application.ports import AccountRepositoryPort
from app.auth.domain.token_service import TokenService, TokenSubject
from app.rbac.contracts import RbacQueryPort
from app.shared.domain.exceptions import AuthenticationRequiredError
from app.user.contracts import UserQueryPort
from app.utils.password import verify_password


class AuthenticateCommandHandler:
    def __init__(
        self,
        account_repository: AccountRepositoryPort,
        user_query: UserQueryPort,
        rbac_query: RbacQueryPort,
    ) -> None:
        self._account_repository = account_repository
        self._user_query = user_query
        self._rbac_query = rbac_query

    async def execute(self, email: str, password: str) -> TokenResponse:
        summary = await self._user_query.get_summary_by_email(email)
        if summary is None:
            raise AuthenticationRequiredError("Sai email hoặc mật khẩu")
        if not summary.is_active:
            raise AuthenticationRequiredError("Tài khoản đã bị vô hiệu hóa")

        account = await self._account_repository.get_by_user_id(summary.id)
        if account is None or not verify_password(password, account.hash_password):
            raise AuthenticationRequiredError("Sai email hoặc mật khẩu")

        authorization = await self._rbac_query.get_user_authorization(summary.id)
        subject = TokenSubject(
            user_id=summary.id,
            name=summary.name,
            email=summary.email,
            timezone=summary.timezone,
            role_names=list(authorization.role_names),
            avatar_url=summary.avatar_url,
            permissions=sorted(authorization.permissions),
        )
        access_token, refresh_token = TokenService.create_tokens(subject)
        return TokenResponse(
            access_token=access_token, refresh_token=refresh_token
        )


__all__ = ["AuthenticateCommandHandler"]
