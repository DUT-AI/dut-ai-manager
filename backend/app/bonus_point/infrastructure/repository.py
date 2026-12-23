"""Async SQL repository for the immutable ``bonus_point`` ledger."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.bonus_point.application.ports import BonusPointRepositoryPort
from app.bonus_point.domain.entity import BonusLedgerEntry
from app.bonus_point.domain.value_objects import BonusEntryType, BonusSourceType
from app.bonus_point.infrastructure.model import BonusPointModel
from app.shared.domain.exceptions import ResourceConflictError


class AsyncBonusPointRepository(BonusPointRepositoryPort):
    """Append-only repository on a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, entry: BonusLedgerEntry) -> BonusLedgerEntry:
        model = BonusPointModel.from_entity(entry)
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

    async def get_by_id(self, entry_id: int) -> BonusLedgerEntry | None:
        model = await self.session.get(BonusPointModel, entry_id)
        return model.to_entity() if model is not None else None

    async def get_by_id_for_update(
        self, entry_id: int
    ) -> BonusLedgerEntry | None:
        stmt = (
            select(BonusPointModel)
            .where(BonusPointModel.id == entry_id)
            .with_for_update()
        )
        model = (await self.session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def exists_reversal_for_award(self, award_id: int) -> bool:
        stmt = select(BonusPointModel.id).where(
            BonusPointModel.reference_entry_id == award_id,
            BonusPointModel.entry_type == BonusEntryType.REVERSAL.value,
        )
        stmt = stmt.limit(1)
        return (await self.session.scalar(stmt)) is not None

    async def exists_award_by_source(
        self,
        user_id: int,
        source_type: BonusSourceType,
        source_id: str,
    ) -> bool:
        stmt = select(BonusPointModel.id).where(
            BonusPointModel.user_id == user_id,
            BonusPointModel.source_type == source_type.value,
            BonusPointModel.source_id == source_id,
            BonusPointModel.entry_type == BonusEntryType.AWARD.value,
        )
        stmt = stmt.limit(1)
        return (await self.session.scalar(stmt)) is not None


__all__ = ["AsyncBonusPointRepository"]
