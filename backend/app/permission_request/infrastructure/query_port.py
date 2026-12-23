"""Pure async SQL projections for ``permission_request`` public and read ports."""

from __future__ import annotations

from sqlalchemy import desc, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import PermissionRequestPermission
from app.core.principal import AuthPrincipal
from app.permission_request.application.ports import PermissionRequestReadPort
from app.permission_request.contracts import (
    PermissionCategoryLiteral,
    PermissionQueryPort,
    PermissionRequestSummaryDto,
)
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.infrastructure.model import PermissionRequestModel
from app.permission_request.schemas import (
    PermissionRequestDetailDto,
    to_detail_dto,
    to_summary_dto,
)
from app.shared.domain.exceptions import ForbiddenError


def _can_view_all(principal: AuthPrincipal) -> bool:
    return principal.has_permission(
        PermissionRequestPermission.READ_ALL
    ) or principal.has_permission(PermissionRequestPermission.MANAGE)


class SqlPermissionQueryPort(PermissionQueryPort, PermissionRequestReadPort):
    """Read-side SQL projections on a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_request_summary(
        self, request_id: int, principal: AuthPrincipal
    ) -> PermissionRequestSummaryDto | None:
        model = await self._session.get(PermissionRequestModel, request_id)
        if model is None:
            return None
        entity = model.to_entity()
        if not _can_view_all(principal):
            principal.require_user_resource_access(
                entity.created_by,
                manage_permission=PermissionRequestPermission.READ_ALL,
                message="Bạn không có quyền xem đơn xin phép của người dùng khác",
            )
        return to_summary_dto(entity)

    async def list_requests_for_period(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        user_id: int | None = None,
    ) -> list[PermissionRequestSummaryDto]:
        if user_id is not None and not _can_view_all(principal):
            principal.require_user_resource_access(
                user_id,
                manage_permission=PermissionRequestPermission.READ_ALL,
                message="Bạn không có quyền xem đơn xin phép của người dùng khác",
            )
        target_user_id = user_id
        if target_user_id is None and not _can_view_all(principal):
            if principal.id is None:
                raise ForbiddenError("Không xác định được người dùng hiện tại")
            target_user_id = principal.id

        stmt = select(PermissionRequestModel).where(
            extract("month", PermissionRequestModel.created_at) == month,
            extract("year", PermissionRequestModel.created_at) == year,
        )
        if target_user_id is not None:
            stmt = stmt.where(PermissionRequestModel.created_by == target_user_id)
        stmt = stmt.order_by(
            desc(PermissionRequestModel.created_at),
            desc(PermissionRequestModel.id),
        ).limit(1000)
        models = (await self._session.scalars(stmt)).all()
        return [to_summary_dto(model.to_entity()) for model in models]

    async def has_approved_request_for_target(
        self,
        user_id: int,
        *,
        category: PermissionCategoryLiteral,
        meeting_id: int | None = None,
        homework_id: int | None = None,
    ) -> bool:
        stmt = select(PermissionRequestModel).where(
            PermissionRequestModel.created_by == user_id,
            PermissionRequestModel.status == PermissionStatus.APPROVED.value,
            PermissionRequestModel.category == category,
        )
        models = (await self._session.scalars(stmt)).all()
        for model in models:
            summary = to_summary_dto(model.to_entity())
            if meeting_id is not None and summary.meeting_id != meeting_id:
                continue
            if homework_id is not None and summary.homework_id != homework_id:
                continue
            return True
        return False

    async def list_requests(
        self,
        *,
        status: PermissionStatus | None,
        category: PermissionCategory | None,
        user_id: int | None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[PermissionRequestSummaryDto], int]:
        conditions = []
        if status is not None:
            conditions.append(PermissionRequestModel.status == status.value)
        if category is not None:
            conditions.append(PermissionRequestModel.category == category.value)
        if user_id is not None:
            conditions.append(PermissionRequestModel.created_by == user_id)
        if month is not None:
            conditions.append(
                extract("month", PermissionRequestModel.created_at) == month
            )
        if year is not None:
            conditions.append(
                extract("year", PermissionRequestModel.created_at) == year
            )

        total = int(
            await self._session.scalar(
                select(func.count(PermissionRequestModel.id)).where(*conditions)
            )
            or 0
        )
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        stmt = (
            select(PermissionRequestModel)
            .where(*conditions)
            .order_by(
                desc(PermissionRequestModel.created_at),
                desc(PermissionRequestModel.id),
            )
            .offset((safe_page - 1) * safe_size)
            .limit(safe_size)
        )
        models = (await self._session.scalars(stmt)).all()
        return [to_summary_dto(model.to_entity()) for model in models], total

    async def get_request_detail(
        self, request_id: int
    ) -> PermissionRequestDetailDto | None:
        model = await self._session.get(PermissionRequestModel, request_id)
        if model is None:
            return None
        return to_detail_dto(model.to_entity())


__all__ = ["SqlPermissionQueryPort"]
