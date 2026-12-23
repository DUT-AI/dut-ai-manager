"""Pure async SQL projections for ``bonus_point`` public and read ports."""

from __future__ import annotations

from sqlalchemy import desc, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.bonus_point.application.dtos import to_bonus_dto
from app.bonus_point.application.ports import BonusPointReadPort
from app.bonus_point.contracts import (
    BonusAwardStatusLiteral,
    BonusLedgerEntryDto,
    BonusPointQueryPort,
    UserBonusBalanceDto,
)
from app.bonus_point.domain.value_objects import BonusEntryType
from app.bonus_point.infrastructure.model import BonusPointModel
from app.core.permissions import BonusPointPermission
from app.core.principal import AuthPrincipal
from app.shared.domain.datetime_types import ensure_utc


def _reversed_award_ids_subquery():
    reversal_alias = aliased(BonusPointModel)
    return select(reversal_alias.reference_entry_id).where(
        reversal_alias.entry_type == BonusEntryType.REVERSAL.value,
        reversal_alias.reference_entry_id.is_not(None),
    )


class SqlBonusPointQueryPort(BonusPointQueryPort, BonusPointReadPort):
    """Read-side SQL projections on a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_user_net_points(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> UserBonusBalanceDto:
        principal.require_user_resource_access(
            user_id,
            manage_permission=BonusPointPermission.READ_ALL,
            message="Bạn không có quyền xem điểm thưởng của người dùng khác",
        )
        conditions = [BonusPointModel.user_id == user_id]
        if month is not None:
            conditions.append(extract("month", BonusPointModel.date) == month)
        if year is not None:
            conditions.append(extract("year", BonusPointModel.date) == year)
        net = int(
            await self._session.scalar(
                select(func.coalesce(func.sum(BonusPointModel.points), 0)).where(
                    *conditions
                )
            )
            or 0
        )
        return UserBonusBalanceDto(user_id=user_id, net_points=net)

    async def list_entries_for_actor(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> list[BonusLedgerEntryDto]:
        principal.require_user_resource_access(
            user_id,
            manage_permission=BonusPointPermission.READ_ALL,
            message="Bạn không có quyền xem lịch sử điểm thưởng của người dùng khác",
        )
        conditions = [BonusPointModel.user_id == user_id]
        if month is not None:
            conditions.append(extract("month", BonusPointModel.date) == month)
        if year is not None:
            conditions.append(extract("year", BonusPointModel.date) == year)
        stmt = (
            select(BonusPointModel)
            .where(*conditions)
            .order_by(
                desc(BonusPointModel.date),
                desc(BonusPointModel.id),
            )
            .limit(200)
        )
        models = (await self._session.scalars(stmt)).all()
        return await self._enrich_with_reversal_status(
            [to_bonus_dto(model.to_entity()) for model in models]
        )

    async def list_entries(
        self,
        *,
        user_id: int | None,
        entry_type: BonusEntryType | None,
        status: BonusAwardStatusLiteral | None = None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[BonusLedgerEntryDto], int]:
        conditions = []
        if user_id is not None:
            conditions.append(BonusPointModel.user_id == user_id)
        if status is not None:
            conditions.append(
                BonusPointModel.entry_type == BonusEntryType.AWARD.value
            )
            reversed_ids = _reversed_award_ids_subquery()
            if status == "ACTIVE":
                conditions.append(BonusPointModel.id.not_in(reversed_ids))
            elif status == "REVERSED":
                conditions.append(BonusPointModel.id.in_(reversed_ids))
        elif entry_type is not None:
            conditions.append(BonusPointModel.entry_type == entry_type.value)
        if month is not None:
            conditions.append(extract("month", BonusPointModel.date) == month)
        if year is not None:
            conditions.append(extract("year", BonusPointModel.date) == year)

        total = int(
            await self._session.scalar(
                select(func.count(BonusPointModel.id)).where(*conditions)
            )
            or 0
        )
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        stmt = (
            select(BonusPointModel)
            .where(*conditions)
            .order_by(
                desc(BonusPointModel.date),
                desc(BonusPointModel.id),
            )
            .offset((safe_page - 1) * safe_size)
            .limit(safe_size)
        )
        models = (await self._session.scalars(stmt)).all()
        dtos = [to_bonus_dto(model.to_entity()) for model in models]
        return await self._enrich_with_reversal_status(dtos), total

    async def _enrich_with_reversal_status(
        self, entries: list[BonusLedgerEntryDto]
    ) -> list[BonusLedgerEntryDto]:
        award_ids = [e.id for e in entries if e.entry_type == "AWARD"]
        if not award_ids:
            return entries

        stmt = select(BonusPointModel).where(
            BonusPointModel.entry_type == BonusEntryType.REVERSAL.value,
            BonusPointModel.reference_entry_id.in_(award_ids),
        )
        reversals = (await self._session.scalars(stmt)).all()
        reversal_by_award_id = {
            int(r.reference_entry_id): r
            for r in reversals
            if r.reference_entry_id is not None
        }
        if not reversal_by_award_id:
            return entries

        enriched: list[BonusLedgerEntryDto] = []
        for entry in entries:
            reversal = reversal_by_award_id.get(entry.id)
            if reversal is not None:
                enriched.append(
                    entry.model_copy(
                        update={
                            "is_reversed": True,
                            "reversal_reason": reversal.reason,
                            "reversed_at": ensure_utc(reversal.date),
                        }
                    )
                )
            else:
                enriched.append(entry)
        return enriched


__all__ = ["SqlBonusPointQueryPort"]
