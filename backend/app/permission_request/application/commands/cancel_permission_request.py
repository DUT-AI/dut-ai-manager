"""CancelPermissionRequestCommandHandler — SUBMITTED/APPROVED -> CANCELLED."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.principal import AuthPrincipal
from app.permission_request.application.facade_actor import resolve_facade_actor
from app.permission_request.application.ports import PermissionRequestRepositoryPort
from app.permission_request.application.strategies.registry import (
    PermissionStrategyRegistry,
)
from app.permission_request.domain.value_objects import PermissionStatus
from app.permission_request.schemas import (
    PermissionRequestCancelRequest,
    PermissionRequestDetailDto,
    to_detail_dto,
)
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CancelPermissionRequestCommandHandler:
    """Cancel a request and revert approved Phase-4 facade side effects."""

    def __init__(
        self,
        repository: PermissionRequestRepositoryPort,
        uow: AsyncUnitOfWork,
        strategy_registry: PermissionStrategyRegistry,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._strategy_registry = strategy_registry

    async def execute(
        self,
        request_id: int,
        data: PermissionRequestCancelRequest,
        actor: AuthPrincipal,
    ) -> PermissionRequestDetailDto:
        cancelled_by = actor.actor_id
        if cancelled_by is None:
            raise ForbiddenError("Không xác định được người hủy đơn")

        async with self._uow:
            request = await self._repository.get_by_id_for_update(request_id)
            if request is None:
                raise EntityNotFoundError(
                    "Không tìm thấy đơn xin phép",
                    details={"request_id": request_id},
                )
            is_creator = actor.id is not None and actor.id == request.created_by
            can_manage = actor.has_permission("permission_request:update") or (
                actor.has_permission("permission_request:delete")
            )
            if not is_creator and not can_manage:
                raise ForbiddenError(
                    "Bạn không có quyền hủy đơn xin phép này",
                    details={"request_id": request_id},
                )

            if request.status == PermissionStatus.APPROVED:
                strategy = self._strategy_registry.get(request.category)
                await strategy.on_deleted(request, resolve_facade_actor(actor))

            request.cancel(
                cancelled_by=cancelled_by,
                cancel_reason=data.cancel_reason,
                now=datetime.now(UTC),
            )
            await self._repository.update(request)
            self._uow.track(request, aggregate_type="permission_request")
            await self._uow.commit()

        return to_detail_dto(request)


__all__ = ["CancelPermissionRequestCommandHandler"]
