"""Async SQL repository for the ``permission_request`` aggregate."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.permission_request.application.ports import PermissionRequestRepositoryPort
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.infrastructure.model import PermissionRequestModel
from app.shared.domain.exceptions import EntityNotFoundError


class AsyncPermissionRequestRepository(PermissionRequestRepositoryPort):
    """Transactional repository on a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, request: PermissionRequest) -> PermissionRequest:
        model = PermissionRequestModel.from_entity(request)
        self.session.add(model)
        await self.session.flush()
        if model.id is not None:
            request.assign_id(model.id)
        return request

    async def update(self, request: PermissionRequest) -> PermissionRequest:
        if request.id is None:
            return await self.add(request)
        model = await self.session.get(PermissionRequestModel, request.id)
        if model is None:
            raise EntityNotFoundError(
                "Không tìm thấy đơn xin phép",
                details={"request_id": request.id},
            )
        model.category = request.category.value
        model.status = request.status.value
        model.note = request.note
        model.payload = request.payload
        model.created_by = request.created_by
        model.updated_by = request.updated_by
        model.decided_by = request.decided_by
        model.decided_at = request.decided_at
        model.decision_note = request.decision_note
        model.cancelled_by = request.cancelled_by
        model.cancelled_at = request.cancelled_at
        model.cancel_reason = request.cancel_reason
        model.updated_at = request.updated_at
        await self.session.flush()
        return request

    async def get_by_id(self, request_id: int) -> PermissionRequest | None:
        model = await self.session.get(PermissionRequestModel, request_id)
        return model.to_entity() if model is not None else None

    async def get_by_id_for_update(
        self, request_id: int
    ) -> PermissionRequest | None:
        stmt = (
            select(PermissionRequestModel)
            .where(PermissionRequestModel.id == request_id)
            .with_for_update()
        )
        model = (await self.session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def exists_active_meeting_request(
        self,
        user_id: int,
        meeting_id: int,
        exclude_request_id: int | None = None,
    ) -> bool:
        stmt = select(PermissionRequestModel.id).where(
            PermissionRequestModel.created_by == user_id,
            PermissionRequestModel.status.in_(
                [
                    PermissionStatus.SUBMITTED.value,
                    PermissionStatus.APPROVED.value,
                ]
            ),
            PermissionRequestModel.category.in_(
                [
                    PermissionCategory.ABSENCE.value,
                    PermissionCategory.LATE.value,
                ]
            ),
            PermissionRequestModel.payload["meeting_id"].as_integer()
            == meeting_id,
        )
        if exclude_request_id is not None:
            stmt = stmt.where(PermissionRequestModel.id != exclude_request_id)
        stmt = stmt.limit(1)
        return (await self.session.scalar(stmt)) is not None


__all__ = ["AsyncPermissionRequestRepository"]
