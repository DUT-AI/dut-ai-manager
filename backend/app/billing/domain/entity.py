"""Pure billing aggregate root and invoice item entities."""

from __future__ import annotations

from datetime import UTC, date, datetime
from enum import StrEnum

from pydantic import Field, model_validator

from app.billing.contracts import InvoiceCreatedEvent, InvoicePaidEvent
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.base_entity import BaseAuditEntity
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.events import DomainEvent
from app.shared.domain.exceptions import (
    BusinessRuleViolationError,
    InvalidStateTransitionError,
    ValidationDomainError,
)


class InvoiceStatus(StrEnum):
    PENDING = "PENDING"
    PAID = "PAID"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class FundCode(StrEnum):
    DUT_AI = "DUT_AI"
    DUT_MAKER = "DUT_MAKER"


class InvoiceItemType(StrEnum):
    VIOLATION = "VIOLATION"
    FUND = "FUND"
    DINING = "DINING"
    OTHER = "OTHER"


class InvoiceItem(BaseAuditEntity):
    """One immutable line item belonging to an invoice."""

    invoice_id: int | None = None
    item_type: InvoiceItemType
    reference_id: int | None = None
    amount: int = 0
    note: str | None = ""

    @model_validator(mode="after")
    def _validate_item_amount(self) -> InvoiceItem:
        if self.amount < 0:
            raise ValidationDomainError(
                "Số tiền dòng hóa đơn không được âm",
                details={"amount": self.amount},
            )
        return self


class Invoice(AggregateRoot[int]):
    """Invoice aggregate owning items, payment state and outbox events."""

    user_id: int = Field(gt=0)
    user_name: str | None = None
    fund_code: str = FundCode.DUT_AI.value
    team_id: int | None = None
    team_name: str | None = None
    amount: int = 0
    status: InvoiceStatus = InvoiceStatus.PENDING
    description: str | None = ""
    reference_code: str
    payment_method: str = "sepay"
    transaction_id: str | None = None
    billing_period: date
    paid_at: datetime | None = None
    items: list[InvoiceItem] = Field(default_factory=list)
    created_by: int | None = None
    updated_by: int | None = None
    is_deleted: bool = False

    def assign_id(self, invoice_id: int) -> None:
        """Bind a persisted id and patch pending event ids."""
        self.id = invoice_id
        for item in self.items:
            item.invoice_id = invoice_id
        patched: list[DomainEvent] = []
        for event in self._pending_events:
            if isinstance(event, InvoiceCreatedEvent):
                patched.append(
                    InvoiceCreatedEvent(
                        invoice_id=invoice_id,
                        user_id=event.user_id,
                        amount=event.amount,
                        reference_code=event.reference_code,
                        billing_period=event.billing_period,
                    )
                )
            elif isinstance(event, InvoicePaidEvent):
                patched.append(
                    InvoicePaidEvent(
                        invoice_id=invoice_id,
                        user_id=event.user_id,
                        amount=event.amount,
                        transaction_id=event.transaction_id,
                    )
                )
            else:
                patched.append(event)
        self._pending_events = patched

    @classmethod
    def create(
        cls,
        *,
        user_id: int,
        fund_code: str,
        billing_period: date,
        items: list[InvoiceItem],
        reference_code: str,
        description: str | None = None,
        team_id: int | None = None,
        payment_method: str = "sepay",
        user_name: str | None = None,
        team_name: str | None = None,
        created_by: int | None = None,
        invoice_id: int | None = None,
    ) -> Invoice:
        """Create a PENDING invoice and record ``InvoiceCreatedEvent``."""
        cleaned_reference = reference_code.strip()
        if not cleaned_reference:
            raise ValidationDomainError("Mã tham chiếu hóa đơn không được để trống")
        if not items:
            raise ValidationDomainError("Hóa đơn phải có ít nhất một dòng thu phí")
        total_amount = sum(item.amount for item in items)
        if total_amount <= 0:
            raise ValidationDomainError(
                "Tổng số tiền hóa đơn phải lớn hơn 0",
                details={"amount": total_amount},
            )
        invoice = cls(
            id=invoice_id,
            user_id=user_id,
            user_name=user_name,
            fund_code=fund_code,
            team_id=team_id,
            team_name=team_name,
            amount=total_amount,
            status=InvoiceStatus.PENDING,
            description=description
            or f"Thanh toán các khoản thu - {cleaned_reference}",
            reference_code=cleaned_reference,
            payment_method=payment_method,
            billing_period=billing_period,
            items=list(items),
            created_by=created_by,
            updated_by=created_by,
        )
        invoice.record_event(
            InvoiceCreatedEvent(
                invoice_id=invoice_id or 0,
                user_id=user_id,
                amount=total_amount,
                reference_code=cleaned_reference,
                billing_period=billing_period,
            )
        )
        return invoice

    def mark_paid(
        self,
        transaction_id: str,
        paid_at: datetime,
        *,
        actor_id: int | None = None,
    ) -> bool:
        """Idempotently transition PENDING -> PAID and record ``InvoicePaidEvent``."""
        cleaned_transaction = transaction_id.strip()
        if not cleaned_transaction:
            raise ValidationDomainError("Mã giao dịch thanh toán không được để trống")
        if self.status == InvoiceStatus.PAID:
            if self.transaction_id == cleaned_transaction:
                return False
            raise BusinessRuleViolationError(
                "Hóa đơn đã được thanh toán bằng một mã giao dịch khác",
                details={"transaction_id": cleaned_transaction},
            )
        if self.status != InvoiceStatus.PENDING:
            raise InvalidStateTransitionError(
                "Chỉ có thể thanh toán hóa đơn đang ở trạng thái PENDING",
                details={"invoice_id": self.id or 0, "status": self.status.value},
            )
        self.status = InvoiceStatus.PAID
        self.transaction_id = cleaned_transaction
        self.paid_at = ensure_utc(paid_at)
        if actor_id is not None:
            self.updated_by = actor_id
        self.bump_version()
        self.record_event(
            InvoicePaidEvent(
                invoice_id=self.id or 0,
                user_id=self.user_id,
                amount=self.amount,
                transaction_id=cleaned_transaction,
            )
        )
        return True

    def _apply_items(self, items: list[InvoiceItem]) -> None:
        if not items:
            raise ValidationDomainError("Hóa đơn phải có ít nhất một dòng thu phí")
        total = sum(item.amount for item in items)
        if total <= 0:
            raise ValidationDomainError("Tổng số tiền hóa đơn phải lớn hơn 0")
        self.items = list(items)
        self.amount = total

    def _apply_metadata(
        self,
        *,
        fund_code: str | None,
        team_id: int | None,
        description: str | None,
        actor_id: int | None,
    ) -> None:
        if fund_code is not None:
            self.fund_code = fund_code
        if team_id is not None:
            self.team_id = team_id
        if description is not None:
            self.description = description
        if actor_id is not None:
            self.updated_by = actor_id

    def _apply_status(
        self,
        *,
        status: InvoiceStatus,
        transaction_id: str | None,
        paid_at: datetime | None,
        actor_id: int | None,
    ) -> bool:
        if status == InvoiceStatus.PAID:
            manual_transaction = transaction_id or self.transaction_id
            if manual_transaction is None:
                manual_transaction = (
                    f"MANUAL_{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
                )
            return self.mark_paid(
                manual_transaction,
                paid_at or datetime.now(UTC),
                actor_id=actor_id,
            )
        self.status = status
        self.transaction_id = None
        self.paid_at = None
        self.bump_version()
        return False

    def apply_update(
        self,
        *,
        fund_code: str | None = None,
        team_id: int | None = None,
        items: list[InvoiceItem] | None = None,
        description: str | None = None,
        status: InvoiceStatus | None = None,
        transaction_id: str | None = None,
        paid_at: datetime | None = None,
        actor_id: int | None = None,
    ) -> bool:
        """Apply optional edits to an invoice; returns whether payment event fired."""
        if items is not None:
            self._apply_items(items)
        self._apply_metadata(
            fund_code=fund_code,
            team_id=team_id,
            description=description,
            actor_id=actor_id,
        )
        if status is not None:
            return self._apply_status(
                status=status,
                transaction_id=transaction_id,
                paid_at=paid_at,
                actor_id=actor_id,
            )
        self.bump_version()
        return False

    def mark_deleted(self, actor_id: int | None = None) -> None:
        """Soft-delete an unpaid invoice."""
        if self.status == InvoiceStatus.PAID:
            raise BusinessRuleViolationError(
                "Không thể xóa hóa đơn đã được thanh toán",
                details={"invoice_id": self.id or 0},
            )
        self.is_deleted = True
        if actor_id is not None:
            self.updated_by = actor_id
        self.bump_version()


__all__ = [
    "FundCode",
    "Invoice",
    "InvoiceItem",
    "InvoiceItemType",
    "InvoiceStatus",
]
