"""Resolve an authorized actor for Phase-4 facade calls."""

from __future__ import annotations

from app.core.permissions import PermissionRequestPermission
from app.core.principal import AuthPrincipal, PrincipalType


def resolve_facade_actor(actor: AuthPrincipal) -> AuthPrincipal:
    """Return the caller when authorized, otherwise a system superuser actor."""
    if actor.is_superuser or actor.has_permission(PermissionRequestPermission.MANAGE):
        return actor
    return AuthPrincipal(
        actor_id=None,
        actor_type=PrincipalType.API_KEY,
        name="PermissionRequest Facade",
        is_superuser=True,
    )


__all__ = ["resolve_facade_actor"]
