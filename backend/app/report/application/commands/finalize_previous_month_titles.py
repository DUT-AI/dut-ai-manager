"""FinalizePreviousMonthTitlesCommandHandler — monthly cron title finalization & notifications."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from loguru import logger

from app.core.principal import AuthPrincipal, PrincipalType
from app.report.application.dtos import RecalculateMonthlyStatsResultDto
from app.report.application.ports import (
    MonthlyTitleNotificationPort,
    ReportWritePort,
)

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _system_principal() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=None,
        actor_type=PrincipalType.API_KEY,
        name="MonthlyTitleCronWorker",
        is_superuser=True,
    )


def resolve_previous_month_vn(now_utc: datetime | None = None) -> tuple[int, int, int]:
    """Return ``(day_vn, prev_month, prev_year)`` anchored to Asia/Ho_Chi_Minh."""
    ref_utc = now_utc if now_utc is not None else datetime.now(UTC)
    now_vn = ref_utc.astimezone(_VN_TZ)
    first_of_current = now_vn.replace(day=1)
    last_of_prev = first_of_current - timedelta(days=1)
    return now_vn.day, last_of_prev.month, last_of_prev.year


class FinalizePreviousMonthTitlesCommandHandler:
    """Recomputes previous month's stats/titles on day 1 (VN) and dispatches notifications."""

    def __init__(
        self,
        write_port: ReportWritePort,
        notification_port: MonthlyTitleNotificationPort,
    ) -> None:
        self._write_port = write_port
        self._notification_port = notification_port

    async def execute(
        self,
        *,
        now_utc: datetime | None = None,
        force: bool = False,
    ) -> RecalculateMonthlyStatsResultDto | None:
        day_vn, prev_month, prev_year = resolve_previous_month_vn(now_utc)
        if not force and day_vn != 1:
            logger.debug(
                f"Skip monthly title finalization: VN day is {day_vn}, not 1"
            )
            return None

        detailed = await self._write_port.recalculate_monthly_stats_detailed(
            _system_principal(), prev_month, prev_year
        )

        notified_users = 0
        for user_result in detailed.user_results:
            try:
                await self._notification_port.notify_user_monthly_title(
                    prev_month, prev_year, user_result
                )
                notified_users += 1
            except Exception as exc:
                logger.error(
                    f"Failed to notify user {user_result.user_id} of monthly title "
                    f"{prev_month:02d}/{prev_year}: {exc}"
                )

        try:
            await self._notification_port.notify_club_monthly_summary(detailed)
        except Exception as exc:
            logger.error(
                f"Failed to send club Discord summary for {prev_month:02d}/{prev_year}: {exc}"
            )

        logger.info(
            f"Finalized monthly titles for {prev_month:02d}/{prev_year}: "
            f"processed={detailed.summary.processed_users}, notified={notified_users}, "
            f"counts={detailed.summary.title_counts}"
        )
        return detailed.summary


__all__ = [
    "FinalizePreviousMonthTitlesCommandHandler",
    "resolve_previous_month_vn",
]
