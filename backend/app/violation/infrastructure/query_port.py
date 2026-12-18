"""Pure async SQL projections for ``violation`` public and read ports."""

from __future__ import annotations

from sqlalchemy import desc, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import ForbiddenError
from app.violation.application.dtos import to_ledger_dto
from app.violation.application.ports import ViolationReadPort
from app.violation.contracts import (
    UserViolationBalanceDto,
    ViolationLedgerEntryDto,
    ViolationQueryPort,
)
from app.violation.domain.constants import ViolationEntryType
from app.violation.infrastructure.model import ViolationModel


def _is_admin(principal: AuthPrincipal) -> bool:
    return principal.is_manager or principal.has_permission("violation:read")


class SqlViolationQueryPort(ViolationQueryPort, ViolationReadPort):
    """Read-side SQL projections on a request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_user_balance(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int | None = None,
        year: int | None = None,
    ) -> UserViolationBalanceDto:
        if not _is_admin(principal) and principal.id != user_id:
            raise ForbiddenError(
                "Bạn không có quyền xem số dư vi phạm của người dùng khác",
                details={"user_id": user_id},
            )
        conditions = [ViolationModel.user_id == user_id]
        if month is not None:
            conditions.append(extract("month", ViolationModel.date) == month)
        if year is not None:
            conditions.append(extract("year", ViolationModel.date) == year)

        total_charges = int(
            await self._session.scalar(
                select(func.count(ViolationModel.id)).where(
                    *conditions,
                    ViolationModel.entry_type
                    == ViolationEntryType.CHARGE.value,
                )
            )
            or 0
        )
        total_waivers = int(
            await self._session.scalar(
                select(func.count(ViolationModel.id)).where(
                    *conditions,
                    ViolationModel.entry_type
                    == ViolationEntryType.WAIVER.value,
                )
            )
            or 0
        )
        active = int(
            await self._session.scalar(
                select(func.coalesce(func.sum(ViolationModel.weight_delta), 0)).where(
                    *conditions
                )
            )
            or 0
        )
        return UserViolationBalanceDto(
            user_id=user_id,
            active_violation_count=active,
            total_charges=total_charges,
            total_waivers=total_waivers,
        )

    async def list_unbilled_active_charges(
        self, user_id: int, month: int, year: int
    ) -> list[ViolationLedgerEntryDto]:
        waiver_alias = aliased(ViolationModel)
        waived_ids = select(waiver_alias.reference_entry_id).where(
            waiver_alias.entry_type == ViolationEntryType.WAIVER.value,
            waiver_alias.reference_entry_id.is_not(None),
        )
        stmt = (
            select(ViolationModel)
            .where(
                ViolationModel.user_id == user_id,
                ViolationModel.entry_type
                == ViolationEntryType.CHARGE.value,
                extract("month", ViolationModel.date) == month,
                extract("year", ViolationModel.date) == year,
                ViolationModel.id.not_in(waived_ids),
            )
            .order_by(
                desc(ViolationModel.date),
                desc(ViolationModel.id),
            )
        )
        models = (await self._session.scalars(stmt)).all()
        return [to_ledger_dto(model.to_entity()) for model in models]

    async def list_entries_for_actor(
        self,
        principal: AuthPrincipal,
        user_id: int,
        limit: int = 50,
    ) -> list[ViolationLedgerEntryDto]:
        if not _is_admin(principal) and principal.id != user_id:
            raise ForbiddenError(
                "Bạn không có quyền xem lịch sử vi phạm của người dùng khác",
                details={"user_id": user_id},
            )
        stmt = (
            select(ViolationModel)
            .where(ViolationModel.user_id == user_id)
            .order_by(
                desc(ViolationModel.date),
                desc(ViolationModel.id),
            )
            .limit(limit)
        )
        models = (await self._session.scalars(stmt)).all()
        return [to_ledger_dto(model.to_entity()) for model in models]

    async def list_entries(
        self,
        *,
        user_id: int | None,
        entry_type: ViolationEntryType | None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ViolationLedgerEntryDto], int]:
        conditions = []
        if user_id is not None:
            conditions.append(ViolationModel.user_id == user_id)
        if entry_type is not None:
            conditions.append(ViolationModel.entry_type == entry_type.value)
        if month is not None:
            conditions.append(extract("month", ViolationModel.date) == month)
        if year is not None:
            conditions.append(extract("year", ViolationModel.date) == year)

        total = int(
            await self._session.scalar(
                select(func.count(ViolationModel.id)).where(*conditions)
            )
            or 0
        )
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        stmt = (
            select(ViolationModel)
            .where(*conditions)
            .order_by(
                desc(ViolationModel.date),
                desc(ViolationModel.id),
            )
            .offset((safe_page - 1) * safe_size)
            .limit(safe_size)
        )
        models = (await self._session.scalars(stmt)).all()
        return [to_ledger_dto(model.to_entity()) for model in models], total


__all__ = ["SqlViolationQueryPort"]
