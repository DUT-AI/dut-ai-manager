"""Frozen billing schemas and DTOs."""

from __future__ import annotations

from datetime import UTC, date, datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.billing.application.qr_generator import QRGenerator
from app.billing.domain.entity import Invoice, InvoiceItemType, InvoiceStatus


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class InvoiceItemCreate(_FrozenDto):
    item_type: InvoiceItemType
    reference_id: int | None = None
    amount: int = 0
    note: str | None = None


class InvoiceItemDto(_FrozenDto):
    id: int
    item_type: InvoiceItemType
    reference_id: int | None = None
    amount: int = 0
    note: str | None = None


class InvoiceTeamInfoDto(_FrozenDto):
    id: int
    team_name: str


class InvoiceCreate(_FrozenDto):
    user_id: int | None = None
    user_ids: list[int] = Field(default_factory=list)
    fund_code: str = "DUT_AI"
    team_id: int | None = None
    items: list[InvoiceItemCreate]
    billing_period: date
    description: str | None = None


class InvoiceUpdate(_FrozenDto):
    fund_code: str | None = None
    team_id: int | None = None
    items: list[InvoiceItemCreate]
    description: str | None = None
    status: InvoiceStatus | None = None


class InvoiceStatusUpdate(_FrozenDto):
    status: InvoiceStatus


class InvoiceResponseDto(_FrozenDto):
    id: int
    user_id: int
    user_name: str | None = None
    fund_code: str = "DUT_AI"
    team_id: int | None = None
    team_name: str | None = None
    amount: int
    status: InvoiceStatus
    description: str | None
    reference_code: str
    payment_method: str
    transaction_id: str | None
    billing_period: date
    created_at: datetime
    updated_at: datetime
    items: list[InvoiceItemDto] = Field(default_factory=list)
    team: InvoiceTeamInfoDto | None = None
    qr_url: str = ""

    @classmethod
    def from_domain(
        cls,
        invoice: Invoice,
        team: InvoiceTeamInfoDto | None = None,
    ) -> InvoiceResponseDto:
        if invoice.id is None:
            raise ValueError("Invoice must have an ID")
        items = [
            InvoiceItemDto(
                id=item.id or 0,
                item_type=item.item_type,
                reference_id=item.reference_id,
                amount=item.amount,
                note=item.note,
            )
            for item in invoice.items
        ]
        effective_team = team
        if effective_team is None and invoice.team_name and invoice.team_id:
            effective_team = InvoiceTeamInfoDto(
                id=invoice.team_id, team_name=invoice.team_name
            )
        return cls(
            id=invoice.id,
            user_id=invoice.user_id,
            user_name=invoice.user_name,
            fund_code=invoice.fund_code,
            team_id=invoice.team_id,
            team_name=invoice.team_name,
            amount=invoice.amount,
            status=invoice.status,
            description=invoice.description,
            reference_code=invoice.reference_code,
            payment_method=invoice.payment_method,
            transaction_id=invoice.transaction_id,
            billing_period=invoice.billing_period,
            created_at=invoice.created_at or datetime.now(UTC),
            updated_at=invoice.updated_at or datetime.now(UTC),
            items=items,
            team=effective_team,
            qr_url=QRGenerator.get_url(invoice),
        )


class SePayWebhookPayload(_FrozenDto):
    id: int = Field(validation_alias=AliasChoices("id", "transaction_id"))
    gateway: str
    transactionDate: str = Field(
        validation_alias=AliasChoices("transaction_date", "transactionDate")
    )
    accountNumber: str = Field(
        validation_alias=AliasChoices("account_number", "accountNumber")
    )
    code: str | None = None
    content: str
    transferType: str
    transferAmount: int = Field(
        validation_alias=AliasChoices("amount", "transferAmount")
    )
    accumulated: int = Field(
        default=0, validation_alias=AliasChoices("accumulator", "accumulated")
    )
    subAccount: str | None = None
    referenceCode: str | None = None
    description: str | None = None


class MonthlyInvoiceItemPreviewDto(_FrozenDto):
    user_id: int
    user_name: str
    violation_count: int
    violation_amount: int
    fund_amount: int
    total_amount: int
    description: str


class MonthlyInvoicePreviewDto(_FrozenDto):
    month: int
    year: int
    items: list[MonthlyInvoiceItemPreviewDto]


class MonthlyInvoiceCreate(_FrozenDto):
    month: int
    year: int
    fund_code: str = "DUT_AI"
    team_id: int | None = None
    user_ids: list[int] = Field(default_factory=list)
    violation_price: int = 20000
    fund_amount: int = 50000
    extra_items: list[InvoiceItemCreate] = Field(default_factory=list)
    execute: bool = False


class MonthlyInvoiceGenerationResult(_FrozenDto):
    preview: MonthlyInvoicePreviewDto
    invoices: list[InvoiceResponseDto] = Field(default_factory=list)


class BillingSummaryDto(_FrozenDto):
    total_amount: int = 0
    paid_amount: int = 0
    unpaid_amount: int = 0


__all__ = [
    "BillingSummaryDto",
    "InvoiceCreate",
    "InvoiceItemCreate",
    "InvoiceItemDto",
    "InvoiceResponseDto",
    "InvoiceStatusUpdate",
    "InvoiceTeamInfoDto",
    "InvoiceUpdate",
    "MonthlyInvoiceCreate",
    "MonthlyInvoiceGenerationResult",
    "MonthlyInvoiceItemPreviewDto",
    "MonthlyInvoicePreviewDto",
    "SePayWebhookPayload",
]
