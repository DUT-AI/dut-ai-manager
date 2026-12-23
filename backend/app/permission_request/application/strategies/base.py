"""Base strategy contract for ``permission_request`` categories."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from app.core.principal import AuthPrincipal
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.value_objects import PermissionCategory


class PermissionStrategy(ABC):
    """Per-category validation and Phase-4 facade side effects."""

    @property
    @abstractmethod
    def category(self) -> PermissionCategory:
        """Category served by this strategy."""
        ...

    @abstractmethod
    async def validate(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
        now: datetime,
    ) -> None:
        """Validate business rules before persisting the request."""
        ...

    @abstractmethod
    async def on_created(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        """Apply side effects after the request is approved."""
        ...

    @abstractmethod
    async def on_deleted(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        """Revert side effects when an approved request is cancelled."""
        ...


__all__ = ["PermissionStrategy"]
