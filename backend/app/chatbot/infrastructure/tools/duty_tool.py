"""Principal-scoped duty tool using ``DutyQueryPort``."""

from __future__ import annotations

from app.chatbot.infrastructure.tools.base import (
    BaseChatbotTool,
    resolve_target_user_id,
)
from app.core.principal import AuthPrincipal
from app.duty.contracts import DutyQueryPort


class DutyTool(BaseChatbotTool):
    name = "get_user_duties"
    description = (
        "Tra cứu lịch trực nhật của một thành viên; quyền truy cập được kiểm tra theo chủ thể."
    )
    parameters = {
        "type": "object",
        "properties": {
            "user_id": {
                "type": "integer",
                "description": "ID thành viên cần tra cứu (mặc định người dùng hiện tại).",
            }
        },
        "required": [],
    }
    required_permissions = []

    def __init__(self, duty_query: DutyQueryPort) -> None:
        self._duty_query = duty_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        target_user_id = resolve_target_user_id(principal, args)
        duties = await self._duty_query.list_duties_for_actor(
            principal, target_user_id
        )
        return {
            "user_id": target_user_id,
            "total_duties": len(duties),
            "duties": [
                {
                    "id": duty.id,
                    "meeting_id": duty.meeting_id,
                    "team_names": list(duty.team_names),
                    "responsible_user_ids": list(duty.responsible_user_ids),
                    "status": duty.status,
                    "duty_date": duty.duty_date.isoformat(),
                }
                for duty in duties
            ],
        }


__all__ = ["DutyTool"]
