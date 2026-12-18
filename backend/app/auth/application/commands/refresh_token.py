"""RefreshTokenCommandHandler — rotate tokens from a valid refresh token."""

from __future__ import annotations

from app.auth.application.dtos import TokenResponse
from app.auth.domain.token_service import TokenService, TokenSubject
from app.rbac.contracts import RbacQueryPort
from app.shared.domain.exceptions import AuthenticationRequiredError
from app.user.contracts import UserQueryPort
from app.utils.password import decode_refresh_token


class RefreshTokenCommandHandler:
    def __init__(
        self, user_query: UserQueryPort, rbac_query: RbacQueryPort
    ) -> None:
        self._user_query = user_query
        self._rbac_query = rbac_query

    async def execute(self, refresh_token_str: str) -> TokenResponse:
        payload = decode_refresh_token(refresh_token_str)
        if payload is None:
            raise AuthenticationRequiredError(
                "Refresh token không hợp lệ hoặc đã hết hạn"
            )

        summary = await self._user_query.get_summary(payload.sub)
        if summary is None or not summary.is_active:
            raise AuthenticationRequiredError(
                "Không tìm thấy người dùng hoặc tài khoản bị vô hiệu hóa"
            )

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
        access_token, new_refresh_token = TokenService.create_tokens(subject)
        return TokenResponse(
            access_token=access_token, refresh_token=new_refresh_token
        )


__all__ = ["RefreshTokenCommandHandler"]
