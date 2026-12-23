"""Unit tests for monthly stats recalculation, title scoring SSOT, and read models."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.permissions import ReportPermission
from app.core.principal import AuthPrincipal, PrincipalType
from app.report.application.commands import RecalculateMonthlyStatsCommandHandler
from app.report.application.dtos import RecalculateMonthlyStatsResultDto
from app.report.domain.title_scoring import (
    TITLE_ACTIVE,
    TITLE_INACTIVE,
    TITLE_NORMAL,
    TITLE_POOR,
    calculate_monthly_title,
    get_violation_penalty,
)
from app.report.infrastructure.monthly_stats_recalculator import (
    SqlMonthlyStatsRecalculator,
)
from app.report.infrastructure.read_models.participation import (
    _compute_participation_stats,
    _count_iso_weeks_in_month,
)
from app.report.infrastructure.read_models.titles import TitleReadModel
from app.shared.domain.exceptions import BusinessRuleViolationError, ForbiddenError


def _manager_principal() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=1,
        actor_type=PrincipalType.USER,
        name="Admin",
        email="admin@dutai.io.vn",
        role_names=["ADMIN"],
        permissions=frozenset({ReportPermission.READ_ALL.value}),
    )


def _member_principal() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=2,
        actor_type=PrincipalType.USER,
        name="Member",
        email="member@dutai.io.vn",
        role_names=["MEMBER"],
        permissions=frozenset(),
    )


class TestViolationPenaltyWeights:
    def test_ssot_weights_for_all_violation_source_types(self):
        assert get_violation_penalty("MEETING_ABSENCE") == 5
        assert get_violation_penalty("HOMEWORK_OVERDUE") == 3
        assert get_violation_penalty("DUTY_OVERDUE") == 3
        assert get_violation_penalty("MEETING_LATE") == 2
        assert get_violation_penalty("MEETING_EVAL_OVERDUE") == 2
        assert get_violation_penalty("MANUAL") == 2
        assert get_violation_penalty("LEGACY_IMPORT") == 2
        assert get_violation_penalty("UNKNOWN_OTHER") == 2
        assert get_violation_penalty(None) == 2


class TestCalculateMonthlyTitle:
    def test_inactive_when_all_zero(self):
        assert (
            calculate_monthly_title(
                total_activity_hours=0.0,
                total_bonus_points=0,
                late_count=0,
                absent_count=0,
                violation_count=0,
                violation_penalty_points=0,
            )
            == TITLE_INACTIVE
        )

    def test_poor_when_violations_ge_3_even_with_high_score(self):
        assert (
            calculate_monthly_title(
                total_activity_hours=20.0,
                total_bonus_points=60,
                late_count=0,
                absent_count=0,
                violation_count=3,
                violation_penalty_points=9,
            )
            == TITLE_POOR
        )

    def test_active_when_net_score_gt_30(self):
        # net = 35 - 4 = 31 > 30
        assert (
            calculate_monthly_title(
                total_activity_hours=10.0,
                total_bonus_points=35,
                late_count=1,
                absent_count=0,
                violation_count=2,
                violation_penalty_points=4,
            )
            == TITLE_ACTIVE
        )

    def test_normal_when_non_attendance_penalty_drops_score_to_30(self):
        # bonus 33 - HOMEWORK_OVERDUE (3) = 30 -> NORMAL (strictly > 30 for ACTIVE)
        assert (
            calculate_monthly_title(
                total_activity_hours=10.0,
                total_bonus_points=33,
                late_count=0,
                absent_count=0,
                violation_count=1,
                violation_penalty_points=3,
            )
            == TITLE_NORMAL
        )


class TestParticipationStatsFixes:
    def test_uses_ledger_bonus_points_not_truncated_hours(self):
        participant_rows = [
            (
                10,
                datetime(2026, 12, 5, 1, 0, tzinfo=UTC),  # 08:00 VN
                datetime(2026, 12, 5, 2, 30, tzinfo=UTC),  # 09:30 VN
            )
        ]
        dto = _compute_participation_stats(
            user_id=10,
            month=12,
            year=2026,
            user=None,
            participant_rows=participant_rows,
            violation_rows=[],
            bonus_points=15,
            active_violation_count=0,
        )
        assert dto.total_hours == 1.5
        assert dto.total_bonus_points == 15
        assert dto.violation_penalty_points == 0
        assert dto.total_points == 15

    def test_weekly_frequency_uses_real_month_iso_weeks(self):
        assert _count_iso_weeks_in_month(2026, 12) == 5
        participant_rows = [
            (
                10,
                datetime(2026, 12, 5, 1, 0, tzinfo=UTC),
                datetime(2026, 12, 5, 3, 0, tzinfo=UTC),
            )
        ]
        dto = _compute_participation_stats(
            user_id=10,
            month=12,
            year=2026,
            user=None,
            participant_rows=participant_rows,
            violation_rows=[],
            bonus_points=2,
            active_violation_count=0,
        )
        assert dto.weekly_frequency == 0.2

    def test_on_time_rate_clamped_and_all_charge_penalties_applied(self):
        # 1 completed session, 2 MEETING_LATE (4) + 1 HOMEWORK_OVERDUE (3) + 1 DUTY_OVERDUE (3) = 10 penalty
        participant_rows = [
            (
                10,
                datetime(2026, 12, 5, 1, 0, tzinfo=UTC),
                datetime(2026, 12, 5, 3, 0, tzinfo=UTC),
            )
        ]
        violation_rows = [
            (10, datetime(2026, 12, 5, 1, 10, tzinfo=UTC), "MEETING_LATE"),
            (10, datetime(2026, 12, 12, 1, 10, tzinfo=UTC), "MEETING_LATE"),
            (10, datetime(2026, 12, 15, 5, 0, tzinfo=UTC), "HOMEWORK_OVERDUE"),
            (10, datetime(2026, 12, 18, 5, 0, tzinfo=UTC), "DUTY_OVERDUE"),
        ]
        dto = _compute_participation_stats(
            user_id=10,
            month=12,
            year=2026,
            user=None,
            participant_rows=participant_rows,
            violation_rows=violation_rows,
            bonus_points=10,
            active_violation_count=4,
        )
        assert dto.on_time_rate == 0.0
        assert dto.late_count == 2
        assert dto.violation_count == 4
        assert dto.violation_penalty_points == 10
        assert dto.total_points == 0


class TestTitleReadModel:
    @pytest.mark.asyncio
    async def test_sorts_all_4_titles_and_subtracts_violation_penalty_points(self):
        session = AsyncMock()
        exec_result = MagicMock()
        # id, name, email, avatar, tz, status, is_deleted, assigned_title, bonus, viol_count, hours, penalty
        exec_result.all.return_value = [
            (4, "Dung", "d@dutai.io.vn", None, "Asia/Ho_Chi_Minh", "ACTIVE", False, TITLE_INACTIVE, 0, 0, 0.0, 0),
            (2, "Binh", "b@dutai.io.vn", None, "Asia/Ho_Chi_Minh", "ACTIVE", False, TITLE_POOR, 5, 3, 2.0, 10),
            (3, "Chi", "c@dutai.io.vn", None, "Asia/Ho_Chi_Minh", "ACTIVE", False, TITLE_NORMAL, 20, 1, 5.0, 3),
            (1, "An", "a@dutai.io.vn", None, "Asia/Ho_Chi_Minh", "ACTIVE", False, TITLE_ACTIVE, 40, 1, 10.0, 3),
        ]
        session.execute.return_value = exec_result

        read_model = TitleReadModel(session)
        items = await read_model.get_titles_report(_manager_principal(), 12, 2026)

        assert [i.title for i in items] == [
            TITLE_ACTIVE,
            TITLE_NORMAL,
            TITLE_POOR,
            TITLE_INACTIVE,
        ]
        assert items[0].total_points == 37  # 40 - 3
        assert items[1].total_points == 17  # 20 - 3
        assert items[2].total_points == -5  # 5 - 10
        assert items[3].total_points == 0


class TestRecalculateMonthlyStatsHandler:
    @pytest.mark.asyncio
    async def test_rejects_invalid_month(self):
        write_port = AsyncMock()
        handler = RecalculateMonthlyStatsCommandHandler(write_port)
        with pytest.raises(BusinessRuleViolationError):
            await handler.execute(_manager_principal(), 13, 2026)

    @pytest.mark.asyncio
    async def test_delegates_to_write_port(self):
        write_port = AsyncMock()
        expected = RecalculateMonthlyStatsResultDto(
            month=12,
            year=2026,
            processed_users=3,
            title_counts={
                TITLE_ACTIVE: 1,
                TITLE_NORMAL: 1,
                TITLE_POOR: 0,
                TITLE_INACTIVE: 1,
            },
        )
        write_port.recalculate_monthly_stats.return_value = expected
        handler = RecalculateMonthlyStatsCommandHandler(write_port)

        result = await handler.execute(_manager_principal(), 12, 2026)
        assert result == expected
        write_port.recalculate_monthly_stats.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_sql_recalculator_requires_manager(self):
        session = AsyncMock()
        recalculator = SqlMonthlyStatsRecalculator(session)
        with pytest.raises(ForbiddenError):
            await recalculator.recalculate_monthly_stats(_member_principal(), 12, 2026)

    @pytest.mark.asyncio
    async def test_sql_recalculator_aggregates_penalties_and_upserts(self):
        session = AsyncMock()
        exec_result = MagicMock()
        # id, name, email, avatar, discord_id, zalo_bot_id, hours, bonus, late, absent, active_viol, penalty
        exec_result.all.return_value = [
            (1, "An", "a@dutai.io.vn", None, "111", None, 12.5, 40, 1, 0, 1, 2),   # net 38 -> ACTIVE
            (2, "Binh", "b@dutai.io.vn", None, "222", None, 4.0, 50, 0, 0, 3, 9),  # viol 3 -> POOR
            (3, "Chi", "c@dutai.io.vn", None, None, None, 0.0, 0, 0, 0, 0, 0),     # all 0 -> INACTIVE
            (4, "Dung", "d@dutai.io.vn", None, None, None, 3.0, 33, 0, 0, 1, 3),   # net 30 -> NORMAL
        ]
        session.execute.side_effect = [exec_result, MagicMock()]

        recalculator = SqlMonthlyStatsRecalculator(session)
        detailed = await recalculator.recalculate_monthly_stats_detailed(
            _manager_principal(), 12, 2026
        )

        assert detailed.summary.month == 12
        assert detailed.summary.year == 2026
        assert detailed.summary.processed_users == 4
        assert detailed.summary.title_counts == {
            TITLE_ACTIVE: 1,
            TITLE_NORMAL: 1,
            TITLE_POOR: 1,
            TITLE_INACTIVE: 1,
        }
        assert detailed.user_results[3].assigned_title == TITLE_NORMAL
        assert detailed.user_results[3].total_score == 30
        assert session.execute.await_count == 2
        session.commit.assert_awaited_once()
