"""AwardBonusPointsCommandHandler — AWARD (+points) for users."""

from __future__ import annotations

from app.bonus_point.application.dtos import BonusAwardCreate, to_bonus_dto
from app.bonus_point.application.period import stats_period
from app.bonus_point.application.ports import BonusPointRepositoryPort
from app.bonus_point.contracts import BonusLedgerEntryDto
from app.bonus_point.domain.entity import BonusLedgerEntry
from app.bonus_point.domain.value_objects import BonusSourceType
from app.core.principal import AuthPrincipal
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserMonthlyStatsPort


class AwardBonusPointsCommandHandler:
    """Create AWARD entries and atomically adjust monthly bonus points."""

    def __init__(
        self,
        repository: BonusPointRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._monthly_stats = monthly_stats

    async def execute(
        self,
        data: BonusAwardCreate,
        actor: AuthPrincipal,
    ) -> list[BonusLedgerEntryDto]:
        occurred_at = ensure_utc(data.occurred_at)
        year, month = stats_period(occurred_at)
        results: list[BonusLedgerEntryDto] = []
        async with self._uow:
            for user_id in list(dict.fromkeys(data.user_ids)):
                award = BonusLedgerEntry.create_award(
                    user_id=user_id,
                    points=data.points,
                    activity_type=data.activity_type,
                    reason=data.reason,
                    occurred_at=occurred_at,
                    source_type=BonusSourceType.MANUAL,
                    source_id=None,
                    created_by=actor.actor_id,
                )
                await self._repository.add(award)
                await self._monthly_stats.adjust_bonus_points(
                    user_id, year, month, data.points
                )
                self._uow.track(award, aggregate_type="bonus_point")
                results.append(to_bonus_dto(award))
            await self._uow.commit()
        return results


__all__ = ["AwardBonusPointsCommandHandler"]
