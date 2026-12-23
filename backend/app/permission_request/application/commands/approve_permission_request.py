"""ApprovePermissionRequestCommandHandler — SUBMITTED -> APPROVED."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.principal import AuthPrincipal
from app.permission_request.application.ports import PermissionRequestRepositoryPort
from app.permission_request.schemas import (
    PermissionRequestApproveRequest,
    PermissionRequestDetailDto,
    to_detail_dto,
)
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class ApprovePermissionRequestCommandHandler:
    """Admin approval of a SUBMITTED request."""

    def __init__(
        self,
        repository: PermissionRequestRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self,
        request_id: int,
        data: PermissionRequestApproveRequest,
        actor: AuthPrincipal,
    ) -> PermissionRequestDetailDto:
        decided_by = actor.actor_id
        if decided_by is None:
            raise ForbiddenError("Không xác định được người duyệt đơn")

        async with self._uow:
            request = await self._repository.get_by_id_for_update(request_id)
            if request is None:
                raise EntityNotFoundError(
                    "Không tìm thấy đơn xin phép",
                    details={"request_id": request_id},
                )
            request.approve(
                decided_by=decided_by,
                decision_note=data.decision_note,
                now=datetime.now(UTC),
            )
            await self._repository.update(request)
            self._uow.track(request, aggregate_type="permission_request")
            await self._uow.commit()

        return to_detail_dto(request)


__all__ = ["ApprovePermissionRequestCommandHandler"]
