"""US2: reminder In-App/scan dedup and pure-CQRS report analytics."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from worker_app.container import build_container

from app.core.principal import AuthPrincipal, PrincipalType
from app.reminder.application.commands import (
    DeleteAllReadNotificationsCommandHandler,
    DeleteNotificationCommandHandler,
    MarkAllNotificationsReadCommandHandler,
    MarkNotificationReadCommandHandler,
    ScanAndSendRemindersCommandHandler,
)
from app.reminder.application.queries import (
    GetUnreadCountQueryHandler,
    ListMyNotificationsQueryHandler,
)
from app.reminder.infrastructure.model import NotificationModel
from app.report.application.queries import (
    GetDailySummaryQueryHandler,
    GetLeaderboardQueryHandler,
    GetMonthlyStatsQueryHandler,
    GetTitlesReportQueryHandler,
)
from app.report.contracts import ReportQueryPort
from app.shared.domain.exceptions import ForbiddenError
from app.user.infrastructure.monthly_stats_model import MonthlyUserStatsModel
from tests.integration.helpers import (
    seed_bonus_award,
    seed_completed_activity,
    seed_homework,
    seed_meeting,
    seed_notification,
    seed_user,
    seed_violation_charge,
)

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _admin_actor(admin_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=admin_id,
        actor_type=PrincipalType.USER,
        name="Phase6 Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def _user_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"User {user_id}",
    )


def test_reminder_in_app_read_delete_and_ownership(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Reminder User")
    other_id = seed_user(sync_session_factory, name="Other User")
    first_id = seed_notification(
        sync_session_factory,
        user_id=user_id,
        title="Thông báo 1",
        content="Nội dung 1",
    )
    seed_notification(
        sync_session_factory,
        user_id=user_id,
        title="Thông báo 2",
        content="Nội dung 2",
    )
    other_notification_id = seed_notification(
        sync_session_factory,
        user_id=other_id,
        title="Thông báo khác",
        content="Nội dung khác",
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                list_handler = await scope.get(ListMyNotificationsQueryHandler)
                unread_handler = await scope.get(GetUnreadCountQueryHandler)
                mark_read = await scope.get(MarkNotificationReadCommandHandler)
                mark_all = await scope.get(
                    MarkAllNotificationsReadCommandHandler
                )
                delete_one = await scope.get(DeleteNotificationCommandHandler)
                delete_all = await scope.get(
                    DeleteAllReadNotificationsCommandHandler
                )
                actor = _user_actor(user_id)
                items, total = await list_handler.execute(
                    actor, page=1, page_size=20
                )
                unread_before = await unread_handler.execute(actor)
                marked = await mark_read.execute(first_id, actor)
                unread_after_one = await unread_handler.execute(actor)
                marked_all = await mark_all.execute(actor)
                unread_after_all = await unread_handler.execute(actor)
                deleted_own = await delete_one.execute(first_id, actor)
                deleted_foreign = await delete_one.execute(
                    other_notification_id, actor
                )
                deleted_read_count = await delete_all.execute(actor)
            return (
                items,
                total,
                unread_before,
                marked,
                unread_after_one,
                marked_all,
                unread_after_all,
                deleted_own,
                deleted_foreign,
                deleted_read_count,
            )
        finally:
            await container.close()

    (
        items,
        total,
        unread_before,
        marked,
        unread_after_one,
        marked_all,
        unread_after_all,
        deleted_own,
        deleted_foreign,
        deleted_read_count,
    ) = asyncio.run(_run())

    assert total == 2
    assert len(items) == 2
    assert all(item.user_id == user_id for item in items)
    assert unread_before.unread_count == 2
    assert marked is not None and marked.is_read is True
    assert unread_after_one.unread_count == 1
    assert marked_all == 1
    assert unread_after_all.unread_count == 0
    assert deleted_own is True
    assert deleted_foreign is False
    assert deleted_read_count == 1

    with sync_session_factory() as session:
        remaining_user_count = int(
            session.scalar(
                select(func.count())
                .select_from(NotificationModel)
                .where(NotificationModel.user_id == user_id)
            )
            or 0
        )
        other_count = int(
            session.scalar(
                select(func.count())
                .select_from(NotificationModel)
                .where(NotificationModel.user_id == other_id)
            )
            or 0
        )
    assert remaining_user_count == 0
    assert other_count == 1


def test_reminder_scan_deduplicates_and_reports(
    isolated_database, sync_session_factory
) -> None:
    user_id = seed_user(sync_session_factory, name="Reminder Scan User")
    now = datetime.now(UTC)
    deadline = now + timedelta(hours=24)
    homework_id = seed_homework(
        sync_session_factory,
        title="Reminder Homework",
        assignee_id=user_id,
        deadline=deadline,
    )

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                scan = await scope.get(ScanAndSendRemindersCommandHandler)
                first = await scan.execute(now=now)
                second = await scan.execute(now=now)
            return first, second
        finally:
            await container.close()

    first, second = asyncio.run(_run())

    assert first.total_tasks_scanned >= 1
    assert first.total_reminders_sent >= 1
    assert second.total_reminders_sent == 0
    assert second.total_skipped_already_sent >= 1

    with sync_session_factory() as session:
        reminder_count = int(
            session.scalar(
                select(func.count())
                .select_from(NotificationModel)
                .where(
                    NotificationModel.user_id == user_id,
                    NotificationModel.task_type == "HOMEWORK",
                    NotificationModel.task_id == homework_id,
                    NotificationModel.reminder_stage == "OFFSET_1D",
                )
            )
            or 0
        )
    assert reminder_count == 1


def test_report_query_port_and_handlers(
    isolated_database, sync_session_factory
) -> None:
    member_id = seed_user(sync_session_factory, name="Report Member")
    admin_id = seed_user(sync_session_factory, name="Report Admin")
    other_id = seed_user(sync_session_factory, name="Report Other")
    now_vn = datetime.now(UTC).astimezone(_VN_TZ)
    target_date = now_vn.date()
    month = target_date.month
    year = target_date.year
    meeting_start = datetime.combine(
        target_date, time(9, 0), tzinfo=_VN_TZ
    ).astimezone(UTC)
    meeting_end = datetime.combine(
        target_date, time(11, 0), tzinfo=_VN_TZ
    ).astimezone(UTC)
    occurred_at = datetime.combine(
        target_date, time(12, 0), tzinfo=_VN_TZ
    ).astimezone(UTC)

    meeting_id = seed_meeting(
        sync_session_factory,
        title="Report Meeting",
        start_time=meeting_start,
        end_time=meeting_end,
    )
    seed_completed_activity(
        sync_session_factory,
        user_id=member_id,
        meeting_id=meeting_id,
        check_in_at=meeting_start,
        check_out_at=meeting_end,
    )
    seed_bonus_award(
        sync_session_factory,
        user_id=member_id,
        points=5,
        reason="Hoạt động tại CLB",
        occurred_at=occurred_at,
    )
    seed_violation_charge(
        sync_session_factory,
        user_id=member_id,
        reason="Vi phạm tháng",
        occurred_at=occurred_at,
    )
    with sync_session_factory() as session:
        session.add(
            MonthlyUserStatsModel(
                user_id=member_id,
                month=month,
                year=year,
                total_activity_hours=2.0,
                total_bonus_points=5,
                late_count=0,
                absent_count=0,
                violation_count=1,
                assigned_title="Tích cực",
            )
        )
        session.commit()

    async def _run():
        container = await build_container()
        try:
            async with container() as scope:
                report_query = await scope.get(ReportQueryPort)
                daily_handler = await scope.get(GetDailySummaryQueryHandler)
                monthly_handler = await scope.get(GetMonthlyStatsQueryHandler)
                leaderboard_handler = await scope.get(GetLeaderboardQueryHandler)
                titles_handler = await scope.get(GetTitlesReportQueryHandler)
                member_actor = _user_actor(member_id)
                admin_actor = _admin_actor(admin_id)
                summary = await report_query.get_member_monthly_summary(
                    member_actor, member_id, month, year
                )
                leaderboard = await report_query.get_monthly_leaderboard(
                    admin_actor, month, year
                )
                forbidden_leaderboard: ForbiddenError | None = None
                try:
                    await report_query.get_monthly_leaderboard(
                        member_actor, month, year
                    )
                except ForbiddenError as exc:
                    forbidden_leaderboard = exc
                forbidden_other: ForbiddenError | None = None
                try:
                    await report_query.get_member_monthly_summary(
                        member_actor, other_id, month, year
                    )
                except ForbiddenError as exc:
                    forbidden_other = exc
                daily = await daily_handler.execute(
                    admin_actor, target_date
                )
                monthly = await monthly_handler.execute(
                    admin_actor, month, year
                )
                leaderboard_handler_result = (
                    await leaderboard_handler.execute(admin_actor, month, year)
                )
                titles = await titles_handler.execute(
                    admin_actor, month, year
                )
            return (
                summary,
                leaderboard,
                forbidden_leaderboard,
                forbidden_other,
                daily,
                monthly,
                leaderboard_handler_result,
                titles,
            )
        finally:
            await container.close()

    (
        summary,
        leaderboard,
        forbidden_leaderboard,
        forbidden_other,
        daily,
        monthly,
        leaderboard_handler_result,
        titles,
    ) = asyncio.run(_run())

    assert summary.user_name == "Report Member"
    assert summary.net_bonus_points == 5
    assert summary.active_violations == 1
    assert summary.attended_meetings == 1
    assert any(
        item.user_id == member_id
        and item.net_bonus_points == 5
        and item.active_violations == 1
        and item.attended_meetings == 1
        for item in leaderboard
    )
    assert isinstance(forbidden_leaderboard, ForbiddenError)
    assert isinstance(forbidden_other, ForbiddenError)
    assert len(daily.meetings) == 1
    assert len(daily.bonus_points) == 1
    assert len(daily.violations) == 1
    assert target_date in monthly.activity_dates
    assert any(item.user_id == member_id for item in leaderboard_handler_result)
    assert len(titles) == 1
    assert titles[0].title == "Tích cực"
    assert titles[0].total_points == 5
    assert titles[0].violation_count == 1
    assert titles[0].hours == 2.0
