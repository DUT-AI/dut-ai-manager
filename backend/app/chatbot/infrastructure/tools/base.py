"""Principal-scoped chatbot tool base and argument helpers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import ValidationDomainError


def resolve_target_user_id(
    principal: AuthPrincipal, args: dict[str, object]
) -> int:
    raw = args.get("user_id")
    if raw is None:
        return principal.user_id
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return int(raw.strip())
        except ValueError as exc:
            raise ValidationDomainError(
                "user_id không hợp lệ", details={"user_id": raw}
            ) from exc
    raise ValidationDomainError("user_id không hợp lệ")


def resolve_optional_int(
    args: dict[str, object], key: str
) -> int | None:
    raw = args.get(key)
    if raw is None:
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return int(raw.strip())
        except ValueError as exc:
            raise ValidationDomainError(
                f"{key} không hợp lệ", details={key: raw}
            ) from exc
    raise ValidationDomainError(f"{key} không hợp lệ")


def resolve_bool(
    args: dict[str, object], key: str, default: bool = False
) -> bool:
    raw = args.get(key)
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        return raw.strip().lower() in {"true", "1", "yes", "on"}
    return default


class BaseChatbotTool(ABC):
    """Abstract executable LLM tool with principal-scoped execution."""

    name: str
    description: str
    parameters: dict[str, object]
    required_permissions: list[str] = []

    def is_allowed(self, user: AuthPrincipal) -> bool:
        if not self.required_permissions:
            return True
        if any(role.lower() == "admin" for role in user.role_names):
            return True
        return any(
            user.has_permission(permission)
            for permission in self.required_permissions
        )

    def to_openai_schema(self) -> dict[str, object]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @abstractmethod
    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        """Execute against contracts ports with mandatory principal context."""
        ...


__all__ = [
    "BaseChatbotTool",
    "resolve_bool",
    "resolve_optional_int",
    "resolve_target_user_id",
]
