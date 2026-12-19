"""Principal-scoped billing tool using ``BillingQueryPort``."""

from __future__ import annotations

from app.billing.contracts import BillingQueryPort
from app.chatbot.infrastructure.tools.base import (
    BaseChatbotTool,
    resolve_optional_int,
    resolve_target_user_id,
)
from app.core.principal import AuthPrincipal


class BillingTool(BaseChatbotTool):
    name = "get_user_invoices"
    description = (
        "Tra cứu hóa đơn của một thành viên; quyền truy cập được kiểm tra theo chủ thể."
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

    def __init__(self, billing_query: BillingQueryPort) -> None:
        self._billing_query = billing_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        target_user_id = resolve_target_user_id(principal, args)
        month = resolve_optional_int(args, "month")
        year = resolve_optional_int(args, "year")
        invoices = await self._billing_query.list_invoices_for_actor(
            principal, target_user_id, month, year
        )
        return {
            "user_id": target_user_id,
            "month": month,
            "year": year,
            "total_invoices": len(invoices),
            "invoices": [
                {
                    "id": invoice.id,
                    "fund_code": invoice.fund_code,
                    "amount": invoice.amount,
                    "status": invoice.status,
                    "billing_period": invoice.billing_period.isoformat(),
                }
                for invoice in invoices
            ],
        }


__all__ = ["BillingTool"]
