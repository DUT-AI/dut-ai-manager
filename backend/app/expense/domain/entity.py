"""Pure expense aggregate root (legacy UUID identity preserved)."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from enum import StrEnum
from uuid import uuid4

from pydantic import Field, model_validator

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.exceptions import ValidationDomainError


class ExpenseStatus(StrEnum):
    UNPAID = "UNPAID"
    PAID = "PAID"


class Expense(AggregateRoot[str]):
    """Outgoing expense invoice aggregate."""

    expense_date: date
    amount: int = Field(gt=0)
    description: str = Field(min_length=1, max_length=500)
    spender_id: int = Field(gt=0)
    fund_code: str = "DUT_AI"
    team_id: int | None = None
    status: ExpenseStatus = ExpenseStatus.UNPAID
    payment_date: date | None = None
    note: str | None = None
    created_by: int | None = None
    updated_by: int | None = None
    is_deleted: bool = False

    @model_validator(mode="after")
    def _validate_expense(self) -> Expense:
        if self.status == ExpenseStatus.PAID and self.payment_date is None:
            self.payment_date = self.expense_date
        if self.status == ExpenseStatus.UNPAID and self.payment_date is not None:
            self.payment_date = None
        return self

    @property
    def category(self) -> str:
        """Derived expense category from description."""
        return self.description

    @property
    def spent_at(self) -> datetime:
        """UTC midnight timestamp derived from the expense date."""
        return datetime.combine(self.expense_date, time.min, tzinfo=UTC)

    @classmethod
    def create(
        cls,
        *,
        expense_date: date,
        amount: int,
        description: str,
        spender_id: int,
        fund_code: str = "DUT_AI",
        team_id: int | None = None,
        status: ExpenseStatus = ExpenseStatus.UNPAID,
        payment_date: date | None = None,
        note: str | None = None,
        created_by: int | None = None,
        expense_id: str | None = None,
    ) -> Expense:
        cleaned_description = description.strip()
        if not cleaned_description:
            raise ValidationDomainError("Mô tả khoản chi không được để trống")
        if amount <= 0:
            raise ValidationDomainError(
                "Số tiền chi phải lớn hơn 0", details={"amount": amount}
            )
        resolved_payment_date = (
            payment_date
            if payment_date is not None
            else (expense_date if status == ExpenseStatus.PAID else None)
        )
        return cls(
            id=expense_id or str(uuid4()),
            expense_date=expense_date,
            amount=amount,
            description=cleaned_description,
            spender_id=spender_id,
            fund_code=fund_code,
            team_id=team_id,
            status=status,
            payment_date=resolved_payment_date,
            note=note,
            created_by=created_by,
            updated_by=created_by,
        )

    def _apply_spender_fields(
        self,
        *,
        spender_id: int | None,
        fund_code: str | None,
        team_id: int | None,
    ) -> None:
        if spender_id is not None:
            if spender_id <= 0:
                raise ValidationDomainError("Người chi không hợp lệ")
            self.spender_id = spender_id
        if fund_code is not None:
            self.fund_code = fund_code
        if team_id is not None:
            self.team_id = team_id

    def _apply_date_amount_fields(
        self,
        *,
        expense_date: date | None,
        amount: int | None,
    ) -> None:
        if expense_date is not None:
            self.expense_date = expense_date
        if amount is not None:
            if amount <= 0:
                raise ValidationDomainError(
                    "Số tiền chi phải lớn hơn 0", details={"amount": amount}
                )
            self.amount = amount

    def _apply_description_fields(
        self,
        *,
        description: str | None,
        note: str | None,
    ) -> None:
        if description is not None:
            cleaned = description.strip()
            if not cleaned:
                raise ValidationDomainError("Mô tả khoản chi không được để trống")
            self.description = cleaned
        if note is not None:
            self.note = note

    def _apply_basic_fields(
        self,
        *,
        expense_date: date | None,
        amount: int | None,
        description: str | None,
        spender_id: int | None,
        fund_code: str | None,
        team_id: int | None,
        note: str | None,
    ) -> None:
        self._apply_spender_fields(
            spender_id=spender_id, fund_code=fund_code, team_id=team_id
        )
        self._apply_date_amount_fields(
            expense_date=expense_date, amount=amount
        )
        self._apply_description_fields(
            description=description, note=note
        )

    def _apply_status_fields(
        self,
        *,
        status: ExpenseStatus | None,
        payment_date: date | None,
    ) -> None:
        if status is not None:
            self.status = status
            if status == ExpenseStatus.PAID:
                if payment_date is None and self.payment_date is None:
                    self.payment_date = self.expense_date
                elif payment_date is not None:
                    self.payment_date = payment_date
            else:
                self.payment_date = None
        if payment_date is not None:
            self.payment_date = payment_date

    def apply_update(
        self,
        *,
        expense_date: date | None = None,
        amount: int | None = None,
        description: str | None = None,
        spender_id: int | None = None,
        fund_code: str | None = None,
        team_id: int | None = None,
        status: ExpenseStatus | None = None,
        payment_date: date | None = None,
        note: str | None = None,
        actor_id: int | None = None,
    ) -> None:
        self._apply_basic_fields(
            expense_date=expense_date,
            amount=amount,
            description=description,
            spender_id=spender_id,
            fund_code=fund_code,
            team_id=team_id,
            note=note,
        )
        self._apply_status_fields(
            status=status, payment_date=payment_date
        )
        if actor_id is not None:
            self.updated_by = actor_id
        self.bump_version()

    def update_status(
        self,
        status: ExpenseStatus,
        *,
        payment_date: date | None = None,
        actor_id: int | None = None,
    ) -> None:
        self.status = status
        if status == ExpenseStatus.PAID:
            self.payment_date = (
                payment_date
                or self.payment_date
                or self.expense_date
            )
        else:
            self.payment_date = None
        if actor_id is not None:
            self.updated_by = actor_id
        self.bump_version()

    def mark_deleted(self, actor_id: int | None = None) -> None:
        self.is_deleted = True
        if actor_id is not None:
            self.updated_by = actor_id
        self.bump_version()


__all__ = ["Expense", "ExpenseStatus"]
