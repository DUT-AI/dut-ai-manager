"""Pure async SQL projections for ``violation`` public and read ports."""

from __future__ import annotations

from sqlalchemy import desc, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.permissions import ViolationPermission
from app.core.principal import AuthPrincipal
from app.shared.domain.datetime_types import ensure_utc
from app.violation.application.dtos import to_ledger_dto
from app.violation.application.ports import ViolationReadPort
from app.violation.contracts import (
    UserViolationBalanceDto,
    ViolationChargeStatusLiteral,
    ViolationLedgerEntryDto,
    ViolationQueryPort,
    ViolationSummaryDto,
)
from app.violation.domain.constants import ViolationEntryType
from app.violation.infrastructure.model import ViolationModel


def _waived_charge_ids_subquery():
    waiver_alias = aliased(ViolationModel)
    return select(waiver_alias.reference_entry_id).where(
        waiver_alias.entry_type == ViolationEntryType.WAIVER.value,
        waiver_alias.reference_entry_id.is_not(None),
    )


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
        principal.require_user_resource_access(
            user_id,
            manage_permission=ViolationPermission.READ_ALL,
            message="Bạn không có quyền xem số dư vi phạm của người dùng khác",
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
        waived_ids = _waived_charge_ids_subquery()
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
        principal.require_user_resource_access(
            user_id,
            manage_permission=ViolationPermission.READ_ALL,
            message="Bạn không có quyền xem lịch sử vi phạm của người dùng khác",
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
        return await self._enrich_with_waiver_status(
            [to_ledger_dto(model.to_entity()) for model in models]
        )

    async def list_entries(
        self,
        *,
        user_id: int | None,
        entry_type: ViolationEntryType | None,
        status: ViolationChargeStatusLiteral | None = None,
        month: int | None,
        year: int | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ViolationLedgerEntryDto], int]:
        conditions = []
        if user_id is not None:
            conditions.append(ViolationModel.user_id == user_id)
        if status is not None:
            conditions.append(
                ViolationModel.entry_type == ViolationEntryType.CHARGE.value
            )
            waived_ids = _waived_charge_ids_subquery()
            if status == "ACTIVE":
                conditions.append(ViolationModel.id.not_in(waived_ids))
            elif status == "WAIVED":
                conditions.append(ViolationModel.id.in_(waived_ids))
        elif entry_type is not None:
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
        dtos = [to_ledger_dto(model.to_entity()) for model in models]
        return await self._enrich_with_waiver_status(dtos), total

    async def get_summary(
        self,
        *,
        user_id: int | None = None,
        month: int | None = None,
        year: int | None = None,
    ) -> ViolationSummaryDto:
        charge_conditions = [
            ViolationModel.entry_type == ViolationEntryType.CHARGE.value
        ]
        if user_id is not None:
            charge_conditions.append(ViolationModel.user_id == user_id)
        if month is not None:
            charge_conditions.append(
                extract("month", ViolationModel.date) == month
            )
        if year is not None:
            charge_conditions.append(
                extract("year", ViolationModel.date) == year
            )

        waived_ids = _waived_charge_ids_subquery()
        total_charges = int(
            await self._session.scalar(
                select(func.count(ViolationModel.id)).where(*charge_conditions)
            )
            or 0
        )
        total_waivers = int(
            await self._session.scalar(
                select(func.count(ViolationModel.id)).where(
                    *charge_conditions,
                    ViolationModel.id.in_(waived_ids),
                )
            )
            or 0
        )
        affected_users_count = int(
            await self._session.scalar(
                select(func.count(func.distinct(ViolationModel.user_id))).where(
                    *charge_conditions,
                    ViolationModel.id.not_in(waived_ids),
                )
            )
            or 0
        )
        return ViolationSummaryDto(
            active_violation_count=max(0, total_charges - total_waivers),
            total_charges=total_charges,
            total_waivers=total_waivers,
            affected_users_count=affected_users_count,
        )

    async def _enrich_with_waiver_status(
        self, entries: list[ViolationLedgerEntryDto]
    ) -> list[ViolationLedgerEntryDto]:
        charge_ids = [e.id for e in entries if e.entry_type == "CHARGE"]
        if not charge_ids:
            return entries

        stmt = select(ViolationModel).where(
            ViolationModel.entry_type == ViolationEntryType.WAIVER.value,
            ViolationModel.reference_entry_id.in_(charge_ids),
        )
        waivers = (await self._session.scalars(stmt)).all()
        waiver_by_charge_id = {
            int(w.reference_entry_id): w
            for w in waivers
            if w.reference_entry_id is not None
        }
        if not waiver_by_charge_id:
            return entries

        enriched: list[ViolationLedgerEntryDto] = []
        for entry in entries:
            waiver = waiver_by_charge_id.get(entry.id)
            if waiver is not None:
                enriched.append(
                    entry.model_copy(
                        update={
                            "is_waived": True,
                            "waiver_reason": waiver.reason,
                            "waived_at": ensure_utc(waiver.date),
                        }
                    )
                )
            else:
                enriched.append(entry)
        return enriched


__all__ = ["SqlViolationQueryPort"]
