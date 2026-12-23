"""Principal-scoped violation tool using ``ViolationQueryPort``."""

from __future__ import annotations

from app.chatbot.infrastructure.tools.base import (
    BaseChatbotTool,
    resolve_optional_int,
    resolve_target_user_id,
)
from app.core.principal import AuthPrincipal
from app.violation.contracts import ViolationQueryPort


class ViolationTool(BaseChatbotTool):
    name = "get_user_violations"
    description = (
        "Tra cứu lịch sử vi phạm và số dư vi phạm của một thành viên; quyền truy cập được kiểm tra theo chủ thể."
    )
    parameters = {
        "type": "object",
        "properties": {
            "user_id": {
                "type": "integer",
                "description": "ID thành viên cần tra cứu (mặc định người dùng hiện tại).",
            },
            "limit": {
                "type": "integer",
                "description": "Số bút toán tối đa (mặc định 10).",
            },
        },
        "required": [],
    }
    required_permissions = []

    def __init__(self, violation_query: ViolationQueryPort) -> None:
        self._violation_query = violation_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        target_user_id = resolve_target_user_id(principal, args)
        limit = resolve_optional_int(args, "limit") or 10
        entries = await self._violation_query.list_entries_for_actor(
            principal, target_user_id, limit
        )
        balance = await self._violation_query.get_user_balance(
            principal, target_user_id
        )
        return {
            "user_id": target_user_id,
            "active_violation_count": balance.active_violation_count,
            "total_charges": balance.total_charges,
            "total_waivers": balance.total_waivers,
            "total_entries": len(entries),
            "entries": [
                {
                    "id": entry.id,
                    "entry_type": entry.entry_type,
                    "weight_delta": entry.weight_delta,
                    "reference_entry_id": entry.reference_entry_id,
                    "source_type": entry.source_type,
                    "source_id": entry.source_id,
                    "reason": entry.reason,
                    "occurred_at": entry.occurred_at.isoformat(),
                }
                for entry in entries
            ],
        }


__all__ = ["ViolationTool"]
