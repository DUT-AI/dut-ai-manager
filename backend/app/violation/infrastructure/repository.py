"""Async SQL repository for the immutable ``violation`` ledger."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.domain.exceptions import ResourceConflictError
from app.violation.application.ports import ViolationRepositoryPort
from app.violation.domain.constants import (
    ViolationEntryType,
    ViolationSourceType,
)
from app.violation.domain.entity import ViolationLedgerEntry
from app.violation.infrastructure.model import ViolationModel


class AsyncViolationRepository(ViolationRepositoryPort):
    """Append-only repository on a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, entry: ViolationLedgerEntry) -> ViolationLedgerEntry:
        model = ViolationModel.from_entity(entry)
        self.session.add(model)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise ResourceConflictError(
                "Bút toán đối ứng cho bút toán gốc đã tồn tại hoặc vi phạm ràng buộc dữ liệu",
                details={
                    "user_id": entry.user_id,
                    "reference_entry_id": entry.reference_entry_id,
                },
            ) from exc
        if model.id is not None:
            entry.assign_id(model.id)
        return entry

    async def get_by_id(self, entry_id: int) -> ViolationLedgerEntry | None:
        model = await self.session.get(ViolationModel, entry_id)
        return model.to_entity() if model is not None else None

    async def get_by_id_for_update(
        self, entry_id: int
    ) -> ViolationLedgerEntry | None:
        stmt = (
            select(ViolationModel)
            .where(ViolationModel.id == entry_id)
            .with_for_update()
        )
        model = (await self.session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def exists_charge_by_source(
        self,
        user_id: int,
        source_type: ViolationSourceType,
        source_id: str,
    ) -> bool:
        stmt = select(ViolationModel.id).where(
            ViolationModel.user_id == user_id,
            ViolationModel.source_type == source_type.value,
            ViolationModel.source_id == source_id,
            ViolationModel.entry_type == ViolationEntryType.CHARGE.value,
        )
        stmt = stmt.limit(1)
        return (await self.session.scalar(stmt)) is not None

    async def exists_waiver_for_charge(self, charge_id: int) -> bool:
        stmt = select(ViolationModel.id).where(
            ViolationModel.reference_entry_id == charge_id,
            ViolationModel.entry_type == ViolationEntryType.WAIVER.value,
        )
        stmt = stmt.limit(1)
        return (await self.session.scalar(stmt)) is not None


__all__ = ["AsyncViolationRepository"]
