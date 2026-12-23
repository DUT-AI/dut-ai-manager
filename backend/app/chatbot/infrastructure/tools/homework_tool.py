"""Principal-scoped homework tool using ``HomeworkQueryPort``."""

from __future__ import annotations

from app.chatbot.infrastructure.tools.base import (
    BaseChatbotTool,
    resolve_target_user_id,
)
from app.core.principal import AuthPrincipal
from app.homework.contracts import HomeworkQueryPort


class HomeworkTool(BaseChatbotTool):
    name = "get_user_unsubmitted_homeworks"
    description = (
        "Tra cứu danh sách bài tập chưa nộp của một thành viên; quyền truy cập được kiểm tra theo chủ thể."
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

    def __init__(self, homework_query: HomeworkQueryPort) -> None:
        self._homework_query = homework_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        target_user_id = resolve_target_user_id(principal, args)
        items = await self._homework_query.list_unsubmitted_for_actor(
            principal, target_user_id
        )
        return {
            "user_id": target_user_id,
            "total_unsubmitted": len(items),
            "homeworks": [
                {
                    "homework_id": item.homework_id,
                    "deadline": item.deadline.isoformat(),
                    "is_submitted": item.is_submitted,
                }
                for item in items
            ],
        }


__all__ = ["HomeworkTool"]
