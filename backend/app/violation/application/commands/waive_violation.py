"""WaiveViolationCommandHandler — append WAIVER (-1) for one CHARGE."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    ResourceConflictError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserMonthlyStatsPort
from app.violation.application.dtos import (
    ViolationWaiveRequest,
    to_ledger_dto,
)
from app.violation.application.period import stats_period
from app.violation.application.ports import ViolationRepositoryPort
from app.violation.contracts import ViolationLedgerEntryDto
from app.violation.domain.constants import ViolationEntryType
from app.violation.domain.entity import ViolationLedgerEntry


class WaiveViolationCommandHandler:
    """Append a WAIVER entry referencing one CHARGE and adjust monthly stats."""

    def __init__(
        self,
        repository: ViolationRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._monthly_stats = monthly_stats

    async def execute(
        self,
        entry_id: int,
        data: ViolationWaiveRequest,
        actor: AuthPrincipal,
    ) -> ViolationLedgerEntryDto:
        actor_id = actor.actor_id
        if actor_id is None:
            raise ForbiddenError("Không xác định được người gỡ phạt vi phạm")

        async with self._uow:
            charge = await self._repository.get_by_id_for_update(entry_id)
            if charge is None:
                raise EntityNotFoundError(
                    "Không tìm thấy bút toán vi phạm",
                    details={"entry_id": entry_id},
                )
            if charge.entry_type != ViolationEntryType.CHARGE:
                raise ValidationDomainError(
                    "Chỉ có thể gỡ phạt bút toán CHARGE",
                    details={"entry_id": entry_id},
                )
            if await self._repository.exists_waiver_for_charge(entry_id):
                raise ResourceConflictError(
                    "Bút toán CHARGE đã được gỡ phạt trước đó",
                    details={"entry_id": entry_id},
                )

            waiver = ViolationLedgerEntry.create_waiver(
                charge,
                reason=data.reason,
                actor_id=actor_id,
                occurred_at=datetime.now(UTC),
            )
            await self._repository.add(waiver)
            year, month = stats_period(charge.occurred_at)
            await self._monthly_stats.adjust_violation_count(
                charge.user_id, year, month, -1
            )
            self._uow.track(waiver, aggregate_type="violation")
            await self._uow.commit()

        return to_ledger_dto(waiver)


__all__ = ["WaiveViolationCommandHandler"]
