"""GenerateViolationInvoicesCommandHandler — monthly invoices from active violations."""

from __future__ import annotations

import secrets
import string
from datetime import date

from app.billing.application.ports import InvoiceReadPort, InvoiceRepositoryPort
from app.billing.domain.entity import Invoice, InvoiceItem, InvoiceItemType
from app.billing.schemas import (
    InvoiceItemCreate,
    InvoiceResponseDto,
    MonthlyInvoiceCreate,
    MonthlyInvoiceGenerationResult,
    MonthlyInvoiceItemPreviewDto,
    MonthlyInvoicePreviewDto,
)
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort
from app.violation.contracts import ViolationQueryPort


def _generate_reference_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return f"DUT{''.join(secrets.choice(alphabet) for _ in range(length))}"


class GenerateViolationInvoicesCommandHandler:
    def __init__(
        self,
        repository: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
        violation_query: ViolationQueryPort,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        read_port: InvoiceReadPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._violation_query = violation_query
        self._team_query = team_query
        self._user_query = user_query
        self._read_port = read_port

    @staticmethod
    def _build_invoice_items(
        *,
        violation_count: int,
        violation_total: int,
        fund_amount: int,
        month: int,
        year: int,
        extra_items: list[InvoiceItemCreate],
    ) -> list[InvoiceItem]:
        items: list[InvoiceItem] = []
        if violation_count > 0:
            items.append(
                InvoiceItem(
                    item_type=InvoiceItemType.VIOLATION,
                    amount=violation_total,
                    note=(
                        f"Vi phạm tháng {month:02d}/{year} "
                        f"({violation_count} lỗi)"
                    ),
                )
            )
        if fund_amount > 0:
            items.append(
                InvoiceItem(
                    item_type=InvoiceItemType.FUND,
                    amount=fund_amount,
                    note=f"Tiền quỹ tháng {month:02d}/{year}",
                )
            )
        for extra in extra_items:
            items.append(
                InvoiceItem(
                    item_type=extra.item_type,
                    reference_id=extra.reference_id,
                    amount=extra.amount,
                    note=extra.note or "",
                )
            )
        return items

    @staticmethod
    def _validate_request(data: MonthlyInvoiceCreate) -> list[int]:
        if data.month < 1 or data.month > 12:
            raise ValidationDomainError(
                "Tháng không hợp lệ", details={"month": data.month}
            )
        if data.year <= 0:
            raise ValidationDomainError(
                "Năm không hợp lệ", details={"year": data.year}
            )
        target_uids = list(dict.fromkeys(data.user_ids))
        if not target_uids:
            raise ValidationDomainError(
                "Vui lòng chọn ít nhất 1 thành viên để tạo hóa đơn"
            )
        return target_uids

    async def _load_invoice_dtos(
        self, invoices: list[Invoice]
    ) -> list[InvoiceResponseDto]:
        invoice_dtos: list[InvoiceResponseDto] = []
        for invoice in invoices:
            if invoice.id is None:
                raise EntityNotFoundError("Không thể xác định ID hóa đơn vừa tạo")
            dto = await self._read_port.get_invoice_by_id(invoice.id)
            if dto is None:
                raise EntityNotFoundError(
                    "Không tìm thấy hóa đơn vừa tạo",
                    details={"invoice_id": invoice.id},
                )
            invoice_dtos.append(dto)
        return invoice_dtos

    async def execute(
        self, data: MonthlyInvoiceCreate, actor: AuthPrincipal
    ) -> MonthlyInvoiceGenerationResult:
        target_uids = self._validate_request(data)
        team = (
            await self._team_query.get_team(data.team_id)
            if data.team_id is not None
            else None
        )
        users = await self._user_query.get_summaries_by_ids(target_uids)
        extra_items = data.extra_items
        extra_total = sum(item.amount for item in extra_items)
        preview_items: list[MonthlyInvoiceItemPreviewDto] = []
        invoices: list[Invoice] = []
        for uid in target_uids:
            violations = await self._violation_query.list_unbilled_active_charges(
                uid, data.month, data.year
            )
            violation_count = len(violations)
            violation_total = violation_count * data.violation_price
            total_amount = violation_total + data.fund_amount + extra_total
            if total_amount <= 0:
                continue
            user_summary = users.get(uid)
            user_name = (
                user_summary.name
                if user_summary is not None
                else f"User #{uid}"
            )
            description = f"Hóa đơn tháng {data.month:02d}/{data.year}"
            preview_items.append(
                MonthlyInvoiceItemPreviewDto(
                    user_id=uid,
                    user_name=user_name,
                    violation_count=violation_count,
                    violation_amount=violation_total,
                    fund_amount=data.fund_amount,
                    total_amount=total_amount,
                    description=description,
                )
            )
            if data.execute:
                items = self._build_invoice_items(
                    violation_count=violation_count,
                    violation_total=violation_total,
                    fund_amount=data.fund_amount,
                    month=data.month,
                    year=data.year,
                    extra_items=extra_items,
                )
                invoice = Invoice.create(
                    user_id=uid,
                    fund_code=data.fund_code,
                    team_id=data.team_id,
                    billing_period=date(data.year, data.month, 1),
                    items=items,
                    reference_code=_generate_reference_code(),
                    description=description,
                    user_name=user_name,
                    team_name=team.team_name if team is not None else None,
                    created_by=actor.actor_id,
                )
                invoices.append(invoice)
        invoice_dtos: list[InvoiceResponseDto] = []
        if invoices:
            async with self._uow:
                for invoice in invoices:
                    await self._repository.add(invoice)
                    self._uow.track(invoice, aggregate_type="billing")
                await self._uow.commit()
            invoice_dtos = await self._load_invoice_dtos(invoices)
        return MonthlyInvoiceGenerationResult(
            preview=MonthlyInvoicePreviewDto(
                month=data.month, year=data.year, items=preview_items
            ),
            invoices=invoice_dtos,
        )


__all__ = ["GenerateViolationInvoicesCommandHandler"]
