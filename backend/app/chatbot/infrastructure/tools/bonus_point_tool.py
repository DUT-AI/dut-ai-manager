"""Principal-scoped bonus-point tool using ``BonusPointQueryPort``."""

from __future__ import annotations

from app.bonus_point.contracts import BonusPointQueryPort
from app.chatbot.infrastructure.tools.base import (
    BaseChatbotTool,
    resolve_optional_int,
    resolve_target_user_id,
)
from app.core.principal import AuthPrincipal


class BonusPointTool(BaseChatbotTool):
    name = "get_user_bonus_points"
    description = (
        "Tra cứu lịch sử điểm thưởng và điểm ròng của một thành viên; quyền truy cập được kiểm tra theo chủ thể."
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

    def __init__(self, bonus_query: BonusPointQueryPort) -> None:
        self._bonus_query = bonus_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        target_user_id = resolve_target_user_id(principal, args)
        month = resolve_optional_int(args, "month")
        year = resolve_optional_int(args, "year")
        entries = await self._bonus_query.list_entries_for_actor(
            principal, target_user_id, month, year
        )
        balance = await self._bonus_query.get_user_net_points(
            principal, target_user_id, month, year
        )
        return {
            "user_id": target_user_id,
            "month": month,
            "year": year,
            "net_points": balance.net_points,
            "total_entries": len(entries),
            "entries": [
                {
                    "id": entry.id,
                    "entry_type": entry.entry_type,
                    "points": entry.points,
                    "activity_type": entry.activity_type,
                    "reference_entry_id": entry.reference_entry_id,
                    "reason": entry.reason,
                    "occurred_at": entry.occurred_at.isoformat(),
                }
                for entry in entries
            ],
        }


__all__ = ["BonusPointTool"]
