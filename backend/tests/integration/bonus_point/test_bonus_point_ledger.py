"""US3: BonusPoint immutable ledger, monthly stats and activity scoring."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from worker_app.container import build_container

from app.bonus_point.application.commands import (
    AwardBonusPointsCommandHandler,
    CalculateActivityPointsCommandHandler,
    ReverseBonusPointCommandHandler,
)
from app.bonus_point.application.dtos import (
    BonusAwardCreate,
    BonusReverseRequest,
    CalculateActivityRequest,
)
from app.bonus_point.contracts import BonusPointQueryPort
from app.bonus_point.domain.value_objects import BonusEntryType
from app.bonus_point.infrastructure.model import BonusPointModel
from app.core.principal import AuthPrincipal, PrincipalType
from app.shared.domain.exceptions import DomainError, ResourceConflictError
from app.user.infrastructure.monthly_stats_model import MonthlyUserStatsModel
from tests.integration.helpers import (
    drain_outbox,
    seed_completed_activity,
    seed_meeting,
    seed_user,
)


def _admin_actor(admin_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=admin_id,
        actor_type=PrincipalType.USER,
        name="Phase5 Bonus Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def _monthly_stats(session_factory, user_id: int) -> MonthlyUserStatsModel | None:
    with session_factory() as session:
        return session.scalars(
            select(MonthlyUserStatsModel).where(
                MonthlyUserStatsModel.user_id == user_id
            )
        ).first()


def test_award_reverse_and_duplicate_reversal_conflict(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Bonus Awardee")
    admin_id = seed_user(sync_session_factory, name="Bonus Admin")
    now = datetime.now(UTC)

    async def _award():
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(AwardBonusPointsCommandHandler)
                return await handler.execute(
                    BonusAwardCreate(
                        user_ids=[user_id],
                        points=5,
                        activity_type="CLUB_ACTIVITY",
                        reason="Hoạt động tại CLB",
                        occurred_at=now,
                    ),
                    _admin_actor(admin_id),
                )
        finally:
            await container.close()

    awards = asyncio.run(_award())
    assert len(awards) == 1
    assert awards[0].entry_type == BonusEntryType.AWARD.value
    assert awards[0].points == 5

    stats_after_award = _monthly_stats(sync_session_factory, user_id)
    assert stats_after_award is not None
    assert stats_after_award.total_bonus_points == 5

    async def _reverse_and_query():
        container = await build_container()
        try:
            async with container() as scope:
                reverse_handler = await scope.get(
                    ReverseBonusPointCommandHandler
                )
                reversal = await reverse_handler.execute(
                    awards[0].id,
                    BonusReverseRequest(reason="Hoàn tác điểm thưởng"),
                    _admin_actor(admin_id),
                )
                conflict: DomainError | None = None
                try:
                    await reverse_handler.execute(
                        awards[0].id,
                        BonusReverseRequest(reason="Hoàn tác lần thứ hai"),
                        _admin_actor(admin_id),
                    )
                except DomainError as exc:
                    conflict = exc
                query = await scope.get(BonusPointQueryPort)
                net_after_reverse = await query.get_user_net_points(
                    _admin_actor(admin_id), user_id
                )
            return reversal, conflict, net_after_reverse
        finally:
            await container.close()

    reversal, conflict, net_after_reverse = asyncio.run(_reverse_and_query())

    assert reversal.entry_type == BonusEntryType.REVERSAL.value
    assert reversal.points == -5
    assert reversal.reference_entry_id == awards[0].id
    assert isinstance(conflict, ResourceConflictError)
    assert net_after_reverse.net_points == 0

    stats_after_reverse = _monthly_stats(sync_session_factory, user_id)
    assert stats_after_reverse is not None
    assert stats_after_reverse.total_bonus_points == 0

    with sync_session_factory() as session:
        original = session.get(BonusPointModel, awards[0].id)
        assert original is not None
        assert original.entry_type == BonusEntryType.AWARD.value
        assert original.points == 5
        assert original.reference_entry_id is None

    drain_outbox()
    with sync_session_factory() as session:
        rows = session.execute(
            text(
                "SELECT title FROM notifications WHERE user_id = :uid "
                "ORDER BY id ASC"
            ),
            {"uid": user_id},
        ).all()
    titles = [row.title for row in rows]
    assert titles.count("🏆 THÔNG BÁO CỘNG ĐIỂM THÀNH TÍCH") == 1
    assert titles.count("ℹ️ THÔNG BÁO HOÀN TÁC ĐIỂM THƯỞNG") == 1


def test_calculate_activity_points_awards_and_is_idempotent(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Activity Participant")
    admin_id = seed_user(sync_session_factory, name="Activity Admin")
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Activity Meeting",
        start_time=now - timedelta(hours=3),
        end_time=now - timedelta(hours=1),
    )
    check_in_at = now - timedelta(hours=2)
    check_out_at = now
    seed_completed_activity(
        sync_session_factory,
        user_id=user_id,
        meeting_id=meeting_id,
        check_in_at=check_in_at,
        check_out_at=check_out_at,
    )

    async def _calculate():
        container = await build_container()
        try:
            async with container() as scope:
                handler = await scope.get(
                    CalculateActivityPointsCommandHandler
                )
                request = CalculateActivityRequest(
                    since=now - timedelta(hours=1)
                )
                first = await handler.execute(
                    request, _admin_actor(admin_id)
                )
                second = await handler.execute(
                    request, _admin_actor(admin_id)
                )
            async with container() as scope:
                query = await scope.get(BonusPointQueryPort)
                net = await query.get_user_net_points(
                    _admin_actor(admin_id), user_id
                )
            return first, second, net
        finally:
            await container.close()

    first, second, net = asyncio.run(_calculate())

    assert len(first) == 1
    assert first[0].entry_type == BonusEntryType.AWARD.value
    assert first[0].points == 2
    assert first[0].activity_type == "CLUB_ACTIVITY"
    assert len(second) == 0
    assert net.net_points == 2

    stats = _monthly_stats(sync_session_factory, user_id)
    assert stats is not None
    assert stats.total_bonus_points == 2


__all__ = [
    "test_award_reverse_and_duplicate_reversal_conflict",
    "test_calculate_activity_points_awards_and_is_idempotent",
]
