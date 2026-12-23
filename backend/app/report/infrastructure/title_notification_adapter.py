"""Notification adapter for monthly title finalization (per-user + Discord room)."""

from __future__ import annotations

from dataclasses import dataclass

from loguru import logger

from app.core.config import settings
from app.report.application.dtos import (
    RecalculateMonthlyStatsDetailedResultDto,
    RecalculateMonthlyStatsUserResultDto,
)
from app.report.application.ports import MonthlyTitleNotificationPort
from app.report.domain.title_scoring import (
    TITLE_ACTIVE,
    TITLE_INACTIVE,
    TITLE_NORMAL,
    TITLE_POOR,
)
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.notification_payload import (
    NotificationCategory,
    NotificationLevel,
    NotificationPayload,
)

_TITLE_NOTIFICATION_STYLE: dict[
    str, tuple[NotificationCategory, NotificationLevel, int]
] = {
    TITLE_ACTIVE: (NotificationCategory.BONUS_POINT, NotificationLevel.SUCCESS, 0xF59E0B),
    TITLE_NORMAL: (NotificationCategory.SYSTEM, NotificationLevel.INFO, 0x3B82F6),
    TITLE_POOR: (NotificationCategory.VIOLATION, NotificationLevel.WARNING, 0xEF4444),
    TITLE_INACTIVE: (NotificationCategory.SYSTEM, NotificationLevel.INFO, 0x6B7280),
}


@dataclass(frozen=True)
class _MonthlyTitleRecipient:
    id: int | None
    name: str
    email: str
    avatar_url: str | None = None
    discord_id: str | None = None
    zalo_bot_id: str | None = None


def _format_signed(value: int) -> str:
    return f"+{value}" if value > 0 else str(value)


class MonthlyTitleNotificationAdapter(MonthlyTitleNotificationPort):
    """Dispatches monthly title results to individual members and the club Discord room."""

    def __init__(
        self,
        dispatcher: AsyncNotificationDispatcher,
        *,
        discord_room_id: str | None = None,
    ) -> None:
        self._dispatcher = dispatcher
        self._discord_room_id = (
            discord_room_id
            if discord_room_id is not None
            else settings.DISCORD_TITLE_ROOM_ID
        )

    async def notify_user_monthly_title(
        self,
        month: int,
        year: int,
        user_result: RecalculateMonthlyStatsUserResultDto,
    ) -> None:
        category, level, color_hex = _TITLE_NOTIFICATION_STYLE.get(
            user_result.assigned_title,
            (NotificationCategory.SYSTEM, NotificationLevel.INFO, 0x3B82F6),
        )
        period = f"{month:02d}/{year}"
        recipient = _MonthlyTitleRecipient(
            id=user_result.user_id,
            name=user_result.user_name,
            email=user_result.email,
            avatar_url=user_result.avatar_url,
            discord_id=user_result.discord_id,
            zalo_bot_id=user_result.zalo_bot_id,
        )
        payload = NotificationPayload(
            user_id=user_result.user_id,
            title=f"Kết quả danh hiệu tháng {period}: {user_result.assigned_title}",
            content=(
                f"Hệ thống đã chốt thống kê hoạt động tháng {period}. "
                f"Danh hiệu của bạn là {user_result.assigned_title} "
                f"với tổng điểm {_format_signed(user_result.total_score)}."
            ),
            category=category,
            level=level,
            action_url="/dashboard/activity-reports",
            color_hex=color_hex,
            fields=[
                {"name": "Danh hiệu", "value": user_result.assigned_title, "inline": True},
                {"name": "Giờ sinh hoạt", "value": f"{user_result.total_activity_hours}h", "inline": True},
                {
                    "name": "Điểm tổng",
                    "value": (
                        f"{_format_signed(user_result.total_score)} "
                        f"(+{user_result.total_bonus_points} / -{user_result.violation_penalty_points})"
                    ),
                    "inline": True,
                },
                {
                    "name": "Vi phạm hiệu lực",
                    "value": str(user_result.violation_count),
                    "inline": True,
                },
            ],
        )
        await self._dispatcher.dispatch(recipient, payload)

    async def notify_club_monthly_summary(
        self,
        detailed_result: RecalculateMonthlyStatsDetailedResultDto,
    ) -> None:
        room_id = self._discord_room_id.strip()
        if not room_id:
            logger.warning(
                "DISCORD_TITLE_ROOM_ID is not configured; skipping club monthly title Discord summary."
            )
            return

        summary = detailed_result.summary
        period = f"{summary.month:02d}/{summary.year}"
        counts = summary.title_counts

        top_active = sorted(
            (
                u
                for u in detailed_result.user_results
                if u.assigned_title == TITLE_ACTIVE
            ),
            key=lambda u: (-u.total_score, u.user_name.lower()),
        )[:5]

        fields: list[dict[str, object]] = [
            {"name": "Tổng thành viên", "value": str(summary.processed_users), "inline": True},
            {"name": TITLE_ACTIVE, "value": str(counts.get(TITLE_ACTIVE, 0)), "inline": True},
            {"name": TITLE_NORMAL, "value": str(counts.get(TITLE_NORMAL, 0)), "inline": True},
            {"name": TITLE_POOR, "value": str(counts.get(TITLE_POOR, 0)), "inline": True},
            {"name": TITLE_INACTIVE, "value": str(counts.get(TITLE_INACTIVE, 0)), "inline": True},
        ]
        if top_active:
            top_lines = "\n".join(
                f"{idx + 1}. {u.user_name} ({_format_signed(u.total_score)} điểm, {u.total_activity_hours}h)"
                for idx, u in enumerate(top_active)
            )
            fields.append(
                {
                    "name": "Thành viên Tích cực tiêu biểu",
                    "value": top_lines,
                    "inline": False,
                }
            )

        payload = NotificationPayload(
            user_id=0,
            title=f"Tổng kết danh hiệu hoạt động tháng {period}",
            content=(
                f"Hệ thống đã hoàn tất chốt thống kê và danh hiệu tháng {period} "
                f"cho {summary.processed_users} thành viên đang hoạt động."
            ),
            category=NotificationCategory.BONUS_POINT,
            level=NotificationLevel.SUCCESS,
            action_url="/dashboard/activity-reports",
            color_hex=0xF97316,
            fields=fields,
        )
        await self._dispatcher.dispatch_room(room_id, payload)


__all__ = ["MonthlyTitleNotificationAdapter"]
