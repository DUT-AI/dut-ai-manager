"""Principal-scoped permission-request tool using ``PermissionQueryPort``."""

from __future__ import annotations

from datetime import UTC, datetime

from app.chatbot.infrastructure.tools.base import (
    BaseChatbotTool,
    resolve_optional_int,
    resolve_target_user_id,
)
from app.core.principal import AuthPrincipal
from app.permission_request.contracts import PermissionQueryPort
from app.shared.domain.datetime_types import VN_TZ


class PermissionTool(BaseChatbotTool):
    name = "get_user_permission_requests"
    description = (
        "Tra cứu đơn xin phép theo tháng/năm của một thành viên; quyền truy cập được kiểm tra theo chủ thể."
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
        },
        "required": [],
    }
    required_permissions = []

    def __init__(self, permission_query: PermissionQueryPort) -> None:
        self._permission_query = permission_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        target_user_id = resolve_target_user_id(principal, args)
        now_vn = datetime.now(UTC).astimezone(VN_TZ)
        month = resolve_optional_int(args, "month") or now_vn.month
        year = resolve_optional_int(args, "year") or now_vn.year
        summaries = await self._permission_query.list_requests_for_period(
            principal, month, year, target_user_id
        )
        return {
            "user_id": target_user_id,
            "month": month,
            "year": year,
            "total_requests": len(summaries),
            "requests": [
                {
                    "id": summary.id,
                    "category": summary.category,
                    "status": summary.status,
                    "meeting_id": summary.meeting_id,
                    "old_meeting_id": summary.old_meeting_id,
                    "homework_id": summary.homework_id,
                    "start_time": summary.start_time.isoformat()
                    if summary.start_time is not None
                    else None,
                    "note": summary.note,
                    "created_at": summary.created_at.isoformat(),
                }
                for summary in summaries
            ],
        }


__all__ = ["PermissionTool"]
