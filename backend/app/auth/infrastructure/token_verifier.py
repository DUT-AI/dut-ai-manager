"""JWT access-token verification adapter implementing ``TokenVerifierPort``."""

from __future__ import annotations

from jwt.exceptions import PyJWTError
from loguru import logger

from app.auth.contracts import TokenVerifierPort
from app.core.principal import AuthPrincipal, PrincipalType
from app.rbac.contracts import RbacQueryPort
from app.user.contracts import UserQueryPort
from app.utils.password import decode_access_token


class JwtTokenVerifierAdapter(TokenVerifierPort):
    """Resolves a fresh immutable ``AuthPrincipal`` from an access token."""

    def __init__(
        self,
        user_query: UserQueryPort,
        rbac_query: RbacQueryPort,
    ) -> None:
        self._user_query = user_query
        self._rbac_query = rbac_query

    async def resolve_principal_from_token(
        self, access_token: str
    ) -> AuthPrincipal | None:
        if not access_token or access_token.startswith("sk-"):
            return None
        try:
            payload = decode_access_token(access_token)
        except (PyJWTError, ValueError, KeyError, TypeError) as exc:
            logger.debug(f"JWT decode failed: {exc}")
            return None
        if payload is None or payload.type != "access":
            return None
        summary = await self._user_query.get_summary(int(payload.sub))
        if summary is None or not summary.is_active:
            return None
        authorization = await self._rbac_query.get_user_authorization(summary.id)
        return AuthPrincipal(
            actor_id=summary.id,
            actor_type=PrincipalType.USER,
            name=summary.name,
            email=summary.email,
            timezone=summary.timezone,
            is_superuser=authorization.is_superuser,
            role_names=list(authorization.role_names),
            permissions=frozenset(authorization.permissions),
        )


__all__ = ["JwtTokenVerifierAdapter"]
