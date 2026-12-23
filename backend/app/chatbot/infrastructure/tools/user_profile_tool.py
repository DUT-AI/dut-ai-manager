"""Principal-scoped user profile tool using ``UserQueryPort``."""

from __future__ import annotations

from app.chatbot.infrastructure.tools.base import BaseChatbotTool
from app.core.principal import AuthPrincipal
from app.user.contracts import UserQueryPort


class UserProfileTool(BaseChatbotTool):
    name = "get_my_profile"
    description = "Tra cứu hồ sơ cá nhân của người dùng đang chat."
    parameters = {"type": "object", "properties": {}, "required": []}
    required_permissions = []

    def __init__(self, user_query: UserQueryPort) -> None:
        self._user_query = user_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        summary = await self._user_query.get_summary(principal.user_id)
        if summary is None:
            return {"error": "Không tìm thấy hồ sơ người dùng."}
        return {
            "user_id": summary.id,
            "name": summary.name,
            "email": summary.email,
            "avatar_url": summary.avatar_url,
            "timezone": summary.timezone,
            "is_active": summary.is_active,
        }


__all__ = ["UserProfileTool"]
