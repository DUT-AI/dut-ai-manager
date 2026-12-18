"""Async-only API Gateway authentication dependencies.

Resolves the immutable :class:`AuthPrincipal` from either a JWT access token
(cookie ``access_token`` or ``Authorization: Bearer <jwt>``) or an RBAC API key
(``X-API-Key`` or ``Authorization: Bearer sk-...``). No ``ContextVar`` is used
and no synchronous repository is imported.
"""

from __future__ import annotations

import secrets
from enum import Enum
from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import Depends, Header, Request

from app.auth.contracts import TokenVerifierPort
from app.core.config import settings
from app.core.principal import AuthPrincipal, PrincipalType
from app.rbac.contracts import RbacQueryPort
from app.shared.domain.exceptions import (
    AuthenticationRequiredError,
    ForbiddenError,
)


def _extract_raw_credentials(request: Request) -> tuple[str | None, str | None]:
    """Return ``(jwt_or_bearer_token, api_key)`` from headers/cookies."""
    api_key = request.headers.get("x-api-key")
    authorization = request.headers.get("authorization")

    bearer_token: str | None = None
    if authorization:
        stripped = authorization.strip()
        if stripped.lower().startswith("bearer "):
            bearer_token = stripped[7:].strip() or None

    if bearer_token and bearer_token.startswith("sk-"):
        api_key = api_key or bearer_token
        bearer_token = None

    if not bearer_token:
        bearer_token = request.cookies.get("access_token")
        if bearer_token and bearer_token.startswith("sk-"):
            api_key = api_key or bearer_token
            bearer_token = None

    return bearer_token, api_key


@inject
async def get_current_principal(
    request: Request,
    token_verifier: FromDishka[TokenVerifierPort],
    rbac_query: FromDishka[RbacQueryPort],
) -> AuthPrincipal:
    """Resolve the current immutable principal or raise a domain auth error."""
    token, api_key = _extract_raw_credentials(request)

    if api_key:
        api_key_principal = await rbac_query.verify_api_key(api_key)
        if api_key_principal is None:
            raise AuthenticationRequiredError("Invalid API Key")
        return AuthPrincipal(
            actor_id=api_key_principal.key_id,
            actor_type=PrincipalType.API_KEY,
            name=f"System: {api_key_principal.name}",
            role_names=list(api_key_principal.role_names),
            permissions=set(api_key_principal.permissions),
        )

    if not token:
        raise AuthenticationRequiredError("Not token")

    principal = await token_verifier.resolve_principal_from_token(token)
    if principal is None:
        raise AuthenticationRequiredError("Invalid or expired token")
    return principal


get_current_user = get_current_principal
CurrentUser = Annotated[AuthPrincipal, Depends(get_current_principal)]


class PermissionChecker:
    def __init__(self, permission: str | Enum):
        self.permission = (
            permission.value if isinstance(permission, Enum) else permission
        )

    def __call__(self, current_user: CurrentUser) -> AuthPrincipal:
        if not current_user.has_permission(self.permission):
            raise ForbiddenError(
                f"Missing required permission: {self.permission}",
                details={"permission": self.permission},
            )
        return current_user


def hasPermission(permission: str | Enum):
    """Dependency factory to check for a specific permission."""
    return Depends(PermissionChecker(permission))


def _extract_manage_api_key(
    authorization: str | None, x_webhook_secret: str | None
) -> str | None:
    """Extract MANAGE_API_KEY from Authorization Bearer or X-Webhook-Secret header."""
    if authorization:
        stripped = authorization.strip()
        if stripped.lower().startswith("bearer "):
            token = stripped[7:].strip()
            if token:
                return token
    if x_webhook_secret:
        token = x_webhook_secret.strip()
        if token:
            return token
    return None


def verify_manage_api_key(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_webhook_secret: Annotated[str | None, Header(alias="X-Webhook-Secret")] = None,
) -> None:
    """Verify MANAGE_API_KEY via Authorization Bearer or X-Webhook-Secret header."""
    expected_key = settings.MANAGE_API_KEY.strip()
    provided_key = _extract_manage_api_key(authorization, x_webhook_secret)
    if (
        not expected_key
        or not provided_key
        or not secrets.compare_digest(provided_key, expected_key)
    ):
        raise AuthenticationRequiredError(
            "Invalid or missing MANAGE_API_KEY credentials"
        )


def requireManageApiKey():
    """Dependency factory to verify MANAGE_API_KEY for service/webhook endpoints."""
    return Depends(verify_manage_api_key)


def hasTeamLeaderAccess(target_user_id_param: str = "user_id"):
    async def dependency(request: Request, current_user: CurrentUser):
        roles_lower = [r.lower() for r in current_user.role_names]
        if "admin" in roles_lower:
            return
        if "leader" not in roles_lower:
            raise ForbiddenError("Không có quyền truy cập")

        target_user_id = request.query_params.get(target_user_id_param)
        if not target_user_id:
            try:
                data = await request.json()
                target_user_id = data.get(target_user_id_param)
            except Exception:
                target_user_id = None

        if not target_user_id:
            raise ForbiddenError("Không có quyền vì không chung team")
        raise ForbiddenError("Không có quyền vì không chung team")

    return Depends(dependency)


def onlyEditOrDeleteYourself(target_user_id_param: str = "user_id"):
    async def dependency(request: Request, current_user: CurrentUser):
        roles_lower = [r.lower() for r in current_user.role_names]
        if "admin" in roles_lower:
            return

        target_user_id = request.query_params.get(target_user_id_param)
        if not target_user_id:
            try:
                data = await request.json()
                target_user_id = data.get(target_user_id_param)
            except Exception:
                target_user_id = None

        if (
            not current_user.is_user
            or current_user.id is None
            or target_user_id is None
            or current_user.id != int(target_user_id)
        ):
            raise ForbiddenError("Chỉ được edit thông tin bản thân")

    return Depends(dependency)
