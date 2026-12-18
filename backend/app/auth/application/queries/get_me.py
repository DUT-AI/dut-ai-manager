"""GetMeQueryHandler — current user profile enriched with RBAC authorization."""

from __future__ import annotations

from app.auth.application.dtos import UserReponseMe
from app.rbac.contracts import RbacQueryPort
from app.shared.domain.exceptions import AuthenticationRequiredError
from app.user.contracts import UserQueryPort


class GetMeQueryHandler:
    def __init__(
        self, user_query: UserQueryPort, rbac_query: RbacQueryPort
    ) -> None:
        self._user_query = user_query
        self._rbac_query = rbac_query

    async def execute(self, user_id: int) -> UserReponseMe:
        summary = await self._user_query.get_summary(user_id)
        if summary is None or not summary.is_active:
            raise AuthenticationRequiredError(
                "Không tìm thấy người dùng hoặc tài khoản bị vô hiệu hóa"
            )
        authorization = await self._rbac_query.get_user_authorization(user_id)
        return UserReponseMe(
            id=summary.id,
            name=summary.name,
            email=summary.email,
            avatar_url=summary.avatar_url,
            role_names=list(authorization.role_names),
            permissions=sorted(authorization.permissions),
        )


__all__ = ["GetMeQueryHandler"]
