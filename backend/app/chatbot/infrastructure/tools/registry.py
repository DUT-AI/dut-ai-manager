"""Principal-scoped chatbot tool registry."""

from __future__ import annotations

from app.chatbot.domain.value_objects import ToolRegistryPort
from app.chatbot.infrastructure.tools.base import BaseChatbotTool
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import DomainError


class ChatbotToolRegistry(ToolRegistryPort):
    """Registry providing tool discovery and async execution."""

    def __init__(self, tools: list[BaseChatbotTool]) -> None:
        self._tools: dict[str, BaseChatbotTool] = {}
        for tool in tools:
            self.register(tool)

    def register(self, tool: BaseChatbotTool) -> ChatbotToolRegistry:
        self._tools[tool.name] = tool
        return self

    def unregister(self, tool_name: str) -> None:
        self._tools.pop(tool_name, None)

    def get_tool(self, tool_name: str) -> BaseChatbotTool | None:
        return self._tools.get(tool_name)

    def get_tool_definitions(
        self, user: AuthPrincipal
    ) -> list[dict[str, object]]:
        return [
            tool.to_openai_schema()
            for tool in self._tools.values()
            if tool.is_allowed(user)
        ]

    async def execute_tool(
        self,
        tool_name: str,
        args: dict[str, object],
        user: AuthPrincipal,
    ) -> dict[str, object]:
        tool = self._tools.get(tool_name)
        if tool is None:
            return {"error": f"Không tìm thấy công cụ '{tool_name}'."}
        if not tool.is_allowed(user):
            return {"error": "Bạn không có quyền truy cập dữ liệu từ công cụ này."}
        try:
            return await tool.execute(args, user)
        except DomainError as exc:
            return {
                "error": (
                    f"Lỗi trong quá trình thực thi công cụ '{tool_name}': "
                    f"{exc.message}"
                )
            }
        except ValueError as exc:
            return {
                "error": (
                    f"Lỗi dữ liệu đầu vào cho công cụ '{tool_name}': {exc}"
                )
            }


__all__ = ["ChatbotToolRegistry"]
