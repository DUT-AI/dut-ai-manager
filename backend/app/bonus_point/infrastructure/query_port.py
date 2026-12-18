"""Pure async SQL projections for ``bonus_point`` public and read ports."""

from __future__ import annotations

from sqlalchemy import desc, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bonus_point.application.dtos import to_bonus_dto
from app.bonus_point.application.ports import BonusPointReadPort
from app.bonus_point.contracts import (
    BonusLedgerEntryDto,
    BonusPointQueryPort,
    UserBonusBalanceDto,
)
from app.bonus_point.domain.value_objects import BonusEntryType
from app.bonus_point.infrastructure.model import BonusPointModel
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import ForbiddenError


def _is_admin(principal: AuthPrincipal) -> bool:
    return principal.is_manager or principal.has_permission("bonus_point:read")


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
        if not _is_admin(principal) and principal.id != user_id:
            raise ForbiddenError(
                "Bạn không có quyền xem điểm thưởng của người dùng khác",
                details={"user_id": user_id},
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
        if not _is_admin(principal) and principal.id != user_id:
            raise ForbiddenError(
                "Bạn không có quyền xem lịch sử điểm thưởng của người dùng khác",
                details={"user_id": user_id},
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
        return [to_bonus_dto(model.to_entity()) for model in models]

    async def list_entries(
        self,
        *,
        user_id: int | None,
        entry_type: BonusEntryType | None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[BonusLedgerEntryDto], int]:
        conditions = []
        if user_id is not None:
            conditions.append(BonusPointModel.user_id == user_id)
        if entry_type is not None:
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
        return [to_bonus_dto(model.to_entity()) for model in models], total


__all__ = ["SqlBonusPointQueryPort"]
