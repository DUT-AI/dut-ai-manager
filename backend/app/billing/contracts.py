"""Public contract for the ``billing`` module (Tier 8 — depends_on: ["user", "team", "violation"])."""

from datetime import date
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class InvoiceSummaryDto(_FrozenDto):
    id: int
    user_id: int
    fund_code: str
    amount: int
    status: str
    billing_period: date


class BillingQueryPort(Protocol):
    async def list_invoices_for_actor(
        self,
        principal: AuthPrincipal,
        user_id: int | None = None,
        month: int | None = None,
        year: int | None = None,
    ) -> list[InvoiceSummaryDto]: ...


class InvoiceCreatedEvent(IntegrationEvent):
    invoice_id: int
    user_id: int
    amount: int
    reference_code: str
    billing_period: date


class InvoicePaidEvent(IntegrationEvent):
    invoice_id: int
    user_id: int
    amount: int
    transaction_id: str
