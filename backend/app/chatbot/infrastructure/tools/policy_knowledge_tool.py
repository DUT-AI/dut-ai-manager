"""Policy knowledge tool reading official club/lab violation policies."""

from __future__ import annotations

from pathlib import Path

from app.chatbot.infrastructure.tools.base import BaseChatbotTool
from app.core.principal import AuthPrincipal


class PolicyKnowledgeTool(BaseChatbotTool):
    name = "get_violation_policies"
    description = (
        "Tra cứu tài liệu quy chế chính thức về điểm danh, đi trễ, vắng họp, "
        "nộp bài tập muộn và quy trình nộp đơn xin phép của CLB/Lab."
    )
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Chủ đề quy chế cần tra cứu.",
            }
        },
        "required": [],
    }
    required_permissions = []

    def __init__(self, policy_file_path: Path | None = None) -> None:
        self.policy_file = (
            policy_file_path
            or Path(__file__).resolve().parents[1]
            / "knowledge"
            / "violation_policies.md"
        )

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        try:
            if self.policy_file.exists():
                content = self.policy_file.read_text(encoding="utf-8")
                return {"policy_document": content}
        except OSError:
            return {
                "policy_document": (
                    "Quy chế CLB: Đi trễ trừ 1 điểm, vắng họp không phép trừ 2 điểm, "
                    "nộp bài muộn trừ 1 điểm. Mọi thắc mắc liên hệ HR."
                )
            }
        return {
            "policy_document": (
                "Quy chế CLB: Đi trễ trừ 1 điểm, vắng họp không phép trừ 2 điểm, "
                "nộp bài muộn trừ 1 điểm. Mọi thắc mắc liên hệ HR."
            )
        }


__all__ = ["PolicyKnowledgeTool"]
