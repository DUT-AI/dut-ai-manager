"""CreateViolationChargeCommandHandler — manual CHARGE (+1) for users."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserMonthlyStatsPort
from app.violation.application.dtos import (
    ViolationChargeCreate,
    to_ledger_dto,
)
from app.violation.application.period import stats_period
from app.violation.application.ports import ViolationRepositoryPort
from app.violation.contracts import ViolationLedgerEntryDto
from app.violation.domain.constants import ViolationSourceType
from app.violation.domain.entity import ViolationLedgerEntry


class CreateViolationChargeCommandHandler:
    """Create manual CHARGE entries and atomically adjust monthly stats."""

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
        data: ViolationChargeCreate,
        actor: AuthPrincipal,
    ) -> list[ViolationLedgerEntryDto]:
        occurred_at = ensure_utc(data.occurred_at)
        year, month = stats_period(occurred_at)
        results: list[ViolationLedgerEntryDto] = []
        async with self._uow:
            for user_id in list(dict.fromkeys(data.user_ids)):
                charge = ViolationLedgerEntry.create_charge(
                    user_id=user_id,
                    source_type=ViolationSourceType.MANUAL,
                    source_id=None,
                    reason=data.reason,
                    occurred_at=occurred_at,
                    created_by=actor.actor_id,
                )
                await self._repository.add(charge)
                await self._monthly_stats.adjust_violation_count(
                    user_id, year, month, 1
                )
                self._uow.track(charge, aggregate_type="violation")
                results.append(to_ledger_dto(charge))
            await self._uow.commit()
        return results


__all__ = ["CreateViolationChargeCommandHandler"]
