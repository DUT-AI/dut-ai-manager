"""Resolve an authorized actor for Phase-4 facade calls."""

from __future__ import annotations

from app.core.principal import AuthPrincipal, PrincipalType

_MANAGER_ROLES = frozenset({"admin", "superadmin", "leader", "manager"})


def resolve_facade_actor(actor: AuthPrincipal) -> AuthPrincipal:
    """Return the caller when it is a manager, otherwise a system admin actor."""
    if any(role.lower() in _MANAGER_ROLES for role in actor.role_names):
        return actor
    return AuthPrincipal(
        actor_id=None,
        actor_type=PrincipalType.API_KEY,
        name="PermissionRequest Facade",
        role_names=["admin"],
    )


__all__ = ["resolve_facade_actor"]
