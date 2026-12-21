"""Unit tests for FinalizePreviousMonthTitlesCommandHandler and MonthlyTitleNotificationAdapter."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from app.report.application.commands import (
    FinalizePreviousMonthTitlesCommandHandler,
    resolve_previous_month_vn,
)
from app.report.application.dtos import (
    RecalculateMonthlyStatsDetailedResultDto,
    RecalculateMonthlyStatsResultDto,
    RecalculateMonthlyStatsUserResultDto,
)
from app.report.domain.title_scoring import (
    TITLE_ACTIVE,
    TITLE_INACTIVE,
    TITLE_NORMAL,
    TITLE_POOR,
)
from app.report.infrastructure.title_notification_adapter import (
    MonthlyTitleNotificationAdapter,
)


def _sample_detailed(month: int = 12, year: int = 2026) -> RecalculateMonthlyStatsDetailedResultDto:
    return RecalculateMonthlyStatsDetailedResultDto(
        summary=RecalculateMonthlyStatsResultDto(
            month=month,
            year=year,
            processed_users=2,
            title_counts={
                TITLE_ACTIVE: 1,
                TITLE_NORMAL: 0,
                TITLE_POOR: 1,
                TITLE_INACTIVE: 0,
            },
        ),
        user_results=[
            RecalculateMonthlyStatsUserResultDto(
                user_id=1,
                user_name="Nguyen Van A",
                email="a@dutai.io.vn",
                discord_id="10001",
                assigned_title=TITLE_ACTIVE,
                total_activity_hours=12.5,
                total_bonus_points=40,
                violation_penalty_points=2,
                total_score=38,
                violation_count=1,
            ),
            RecalculateMonthlyStatsUserResultDto(
                user_id=2,
                user_name="Tran Thi B",
                email="b@dutai.io.vn",
                discord_id="10002",
                assigned_title=TITLE_POOR,
                total_activity_hours=2.0,
                total_bonus_points=5,
                violation_penalty_points=11,
                total_score=-6,
                violation_count=3,
            ),
        ],
    )


class TestResolvePreviousMonthVn:
    def test_january_first_vn_resolves_december_previous_year(self):
        # 2026-12-31 17:05 UTC == 2027-01-01 00:05 Asia/Ho_Chi_Minh
        day_vn, prev_month, prev_year = resolve_previous_month_vn(
            datetime(2026, 12, 31, 17, 5, tzinfo=UTC)
        )
        assert day_vn == 1
        assert prev_month == 12
        assert prev_year == 2026

    def test_non_first_day_vn(self):
        # 2026-12-21 10:00 UTC == 2026-12-21 17:00 VN
        day_vn, prev_month, prev_year = resolve_previous_month_vn(
            datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
        )
        assert day_vn == 21
        assert prev_month == 11
        assert prev_year == 2026


class TestFinalizePreviousMonthTitlesCommandHandler:
    @pytest.mark.asyncio
    async def test_skips_when_not_first_day_of_month_vn(self):
        write_port = AsyncMock()
        notif_port = AsyncMock()
        handler = FinalizePreviousMonthTitlesCommandHandler(write_port, notif_port)

        res = await handler.execute(
            now_utc=datetime(2026, 12, 15, 17, 5, tzinfo=UTC)
        )
        assert res is None
        write_port.recalculate_monthly_stats_detailed.assert_not_awaited()
        notif_port.notify_user_monthly_title.assert_not_awaited()
        notif_port.notify_club_monthly_summary.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_finalizes_and_notifies_on_day_1_with_error_isolation(self):
        write_port = AsyncMock()
        write_port.recalculate_monthly_stats_detailed.return_value = _sample_detailed(
            month=12, year=2026
        )
        notif_port = AsyncMock()
        # First user notification fails, second must still run along with club summary
        notif_port.notify_user_monthly_title.side_effect = [
            RuntimeError("Discord rate limit"),
            None,
        ]
        handler = FinalizePreviousMonthTitlesCommandHandler(write_port, notif_port)

        summary = await handler.execute(
            now_utc=datetime(2026, 12, 31, 17, 5, tzinfo=UTC)
        )

        assert summary is not None
        assert summary.month == 12
        assert summary.year == 2026
        assert summary.processed_users == 2
        assert notif_port.notify_user_monthly_title.await_count == 2
        notif_port.notify_club_monthly_summary.assert_awaited_once()


class TestMonthlyTitleNotificationAdapter:
    @pytest.mark.asyncio
    async def test_dispatches_user_and_club_room_notifications(self):
        dispatcher = AsyncMock()
        adapter = MonthlyTitleNotificationAdapter(
            dispatcher, discord_room_id="999888777"
        )
        detailed = _sample_detailed(12, 2026)

        await adapter.notify_user_monthly_title(12, 2026, detailed.user_results[0])
        await adapter.notify_club_monthly_summary(detailed)

        dispatcher.dispatch.assert_awaited_once()
        dispatcher.dispatch_room.assert_awaited_once()
        room_id, room_payload = dispatcher.dispatch_room.call_args.args
        assert room_id == "999888777"
        assert "12/2026" in room_payload.title
        assert any(
            f["name"] == "Thành viên Tích cực tiêu biểu"
            for f in (room_payload.fields or [])
        )

    @pytest.mark.asyncio
    async def test_skips_discord_room_when_room_id_unconfigured(self):
        dispatcher = AsyncMock()
        adapter = MonthlyTitleNotificationAdapter(dispatcher, discord_room_id="")
        detailed = _sample_detailed(12, 2026)

        await adapter.notify_club_monthly_summary(detailed)

        dispatcher.dispatch_room.assert_not_awaited()
