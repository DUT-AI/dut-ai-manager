"""OTHER strategy with no meeting/homework side effects."""

from __future__ import annotations

from datetime import datetime

from app.core.principal import AuthPrincipal
from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import OtherPayload
from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.exceptions import ValidationDomainError


class OtherStrategy(PermissionStrategy):
    """Generic requests stay SUBMITTED and have no external side effects."""

    @property
    def category(self) -> PermissionCategory:
        return PermissionCategory.OTHER

    async def validate(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
        now: datetime,
    ) -> None:
        match request.payload:
            case OtherPayload():
                return
            case _:
                raise ValidationDomainError("Đơn OTHER phải dùng OtherPayload")

    async def on_created(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        return None

    async def on_deleted(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        return None


__all__ = ["OtherStrategy"]
