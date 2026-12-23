"""Principal-scoped report tool using ``ReportQueryPort``."""

from __future__ import annotations

from datetime import UTC, datetime

from app.chatbot.infrastructure.tools.base import (
    BaseChatbotTool,
    resolve_bool,
    resolve_optional_int,
    resolve_target_user_id,
)
from app.core.principal import AuthPrincipal
from app.report.contracts import ReportQueryPort
from app.shared.domain.datetime_types import VN_TZ


class ReportTool(BaseChatbotTool):
    name = "get_monthly_report"
    description = (
        "Tra cứu báo cáo tổng hợp tháng của một thành viên hoặc bảng xếp hạng tháng; quyền truy cập được kiểm tra theo chủ thể."
    )
    parameters = {
        "type": "object",
        "properties": {
            "user_id": {
                "type": "integer",
                "description": "ID thành viên cần tra cứu (mặc định người dùng hiện tại).",
            },
            "month": {
                "type": "integer",
                "description": "Tháng cần tra cứu (1-12).",
            },
            "year": {
                "type": "integer",
                "description": "Năm cần tra cứu.",
            },
            "leaderboard": {
                "type": "boolean",
                "description": "True để lấy bảng xếp hạng tháng (chỉ quản trị viên).",
            },
        },
        "required": [],
    }
    required_permissions = []

    def __init__(self, report_query: ReportQueryPort) -> None:
        self._report_query = report_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        now_vn = datetime.now(UTC).astimezone(VN_TZ)
        month = resolve_optional_int(args, "month") or now_vn.month
        year = resolve_optional_int(args, "year") or now_vn.year
        if resolve_bool(args, "leaderboard"):
            leaderboard = await self._report_query.get_monthly_leaderboard(
                principal, month, year
            )
            return {
                "month": month,
                "year": year,
                "leaderboard": [
                    {
                        "user_id": member.user_id,
                        "user_name": member.user_name,
                        "net_bonus_points": member.net_bonus_points,
                        "active_violations": member.active_violations,
                        "attended_meetings": member.attended_meetings,
                    }
                    for member in leaderboard
                ],
            }
        target_user_id = resolve_target_user_id(principal, args)
        summary = await self._report_query.get_member_monthly_summary(
            principal, target_user_id, month, year
        )
        return {
            "user_id": summary.user_id,
            "user_name": summary.user_name,
            "month": summary.month,
            "year": summary.year,
            "net_bonus_points": summary.net_bonus_points,
            "active_violations": summary.active_violations,
            "attended_meetings": summary.attended_meetings,
        }


__all__ = ["ReportTool"]
