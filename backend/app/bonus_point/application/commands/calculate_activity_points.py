"""CalculateActivityPointsCommandHandler — award activity points from check-outs."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.bonus_point.application.dtos import (
    CalculateActivityRequest,
    to_bonus_dto,
)
from app.bonus_point.application.period import stats_period
from app.bonus_point.application.ports import BonusPointRepositoryPort
from app.bonus_point.contracts import BonusLedgerEntryDto
from app.bonus_point.domain.entity import BonusLedgerEntry
from app.bonus_point.domain.value_objects import BonusSourceType
from app.core.principal import AuthPrincipal
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserMonthlyStatsPort


class CalculateActivityPointsCommandHandler:
    """Compute rounded activity hours and append AWARD ledger entries."""

    def __init__(
        self,
        repository: BonusPointRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
        meeting_query: MeetingQueryPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._monthly_stats = monthly_stats
        self._meeting_query = meeting_query

    async def execute(
        self,
        data: CalculateActivityRequest,
        actor: AuthPrincipal,
    ) -> list[BonusLedgerEntryDto]:
        since = (
            ensure_utc(data.since)
            if data.since is not None
            else datetime.now(UTC) - timedelta(hours=1)
        )
        participants = await self._meeting_query.list_completed_participants_since(
            since
        )
        results: list[BonusLedgerEntryDto] = []
        async with self._uow:
            for participant in participants:
                duration = max(
                    0.0,
                    (
                        participant.check_out_at - participant.check_in_at
                    ).total_seconds(),
                )
                hours = duration / 3600
                points = int(round(hours))
                if points <= 0:
                    continue
                occurred_at = ensure_utc(participant.check_out_at)
                source_id = (
                    f"activity:{participant.user_id}:"
                    f"{occurred_at.date().isoformat()}"
                )
                if await self._repository.exists_award_by_source(
                    participant.user_id,
                    BonusSourceType.ACTIVITY_CALCULATION,
                    source_id,
                ):
                    continue
                award = BonusLedgerEntry.create_award(
                    user_id=participant.user_id,
                    points=points,
                    activity_type="CLUB_ACTIVITY",
                    reason=f"Hoạt động tại CLB: {hours:.2f} giờ",
                    occurred_at=occurred_at,
                    source_type=BonusSourceType.ACTIVITY_CALCULATION,
                    source_id=source_id,
                    created_by=actor.actor_id,
                )
                await self._repository.add(award)
                year, month = stats_period(occurred_at)
                await self._monthly_stats.adjust_bonus_points(
                    participant.user_id, year, month, points
                )
                self._uow.track(award, aggregate_type="bonus_point")
                results.append(to_bonus_dto(award))
            await self._uow.commit()
        return results


__all__ = ["CalculateActivityPointsCommandHandler"]
