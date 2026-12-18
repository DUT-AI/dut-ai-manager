"""ReverseBonusPointCommandHandler — append REVERSAL (-points) for one AWARD."""

from __future__ import annotations

from datetime import UTC, datetime

from app.bonus_point.application.dtos import (
    BonusReverseRequest,
    to_bonus_dto,
)
from app.bonus_point.application.period import stats_period
from app.bonus_point.application.ports import BonusPointRepositoryPort
from app.bonus_point.contracts import BonusLedgerEntryDto
from app.bonus_point.domain.entity import BonusLedgerEntry
from app.bonus_point.domain.value_objects import BonusEntryType
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    ResourceConflictError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserMonthlyStatsPort


class ReverseBonusPointCommandHandler:
    """Append a REVERSAL entry referencing one AWARD and adjust monthly stats."""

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
        entry_id: int,
        data: BonusReverseRequest,
        actor: AuthPrincipal,
    ) -> BonusLedgerEntryDto:
        actor_id = actor.actor_id
        if actor_id is None:
            raise ForbiddenError("Không xác định được người hoàn tác điểm thưởng")

        async with self._uow:
            award = await self._repository.get_by_id_for_update(entry_id)
            if award is None:
                raise EntityNotFoundError(
                    "Không tìm thấy bút toán điểm thưởng",
                    details={"entry_id": entry_id},
                )
            if award.entry_type != BonusEntryType.AWARD:
                raise ValidationDomainError(
                    "Chỉ có thể hoàn tác bút toán AWARD",
                    details={"entry_id": entry_id},
                )
            if await self._repository.exists_reversal_for_award(entry_id):
                raise ResourceConflictError(
                    "Bút toán AWARD đã được hoàn tác trước đó",
                    details={"entry_id": entry_id},
                )

            reversal = BonusLedgerEntry.create_reversal(
                award,
                reason=data.reason,
                actor_id=actor_id,
                occurred_at=datetime.now(UTC),
            )
            await self._repository.add(reversal)
            year, month = stats_period(award.occurred_at)
            await self._monthly_stats.adjust_bonus_points(
                award.user_id, year, month, reversal.points
            )
            self._uow.track(reversal, aggregate_type="bonus_point")
            await self._uow.commit()

        return to_bonus_dto(reversal)


__all__ = ["ReverseBonusPointCommandHandler"]
