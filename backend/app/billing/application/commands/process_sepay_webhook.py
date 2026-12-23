"""ProcessSePayWebhookCommandHandler — idempotent SePay payment webhook."""

from __future__ import annotations

import re
import secrets
from datetime import UTC, datetime

from app.billing.application.ports import InvoiceRepositoryPort
from app.billing.domain.entity import InvoiceStatus
from app.billing.schemas import SePayWebhookPayload
from app.core.config import settings
from app.shared.domain.exceptions import AuthenticationRequiredError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class ProcessSePayWebhookCommandHandler:
    def __init__(
        self,
        repository: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self, data: SePayWebhookPayload, auth_token: str | None
    ) -> bool:
        if settings.SEPAY_WEBHOOK_SECRET:
            if auth_token is None or not secrets.compare_digest(
                auth_token, settings.SEPAY_WEBHOOK_SECRET
            ):
                raise AuthenticationRequiredError("Lỗi xác thực Webhook")

        content = data.content
        transaction_id = str(data.id)
        transfer_amount = data.transferAmount
        match = re.search(r"DUT[A-Z0-9]{6}", content.upper())
        if match is None:
            return False
        reference_code = match.group(0)

        async with self._uow:
            invoice = await self._repository.get_by_reference_code_for_update(
                reference_code
            )
            if invoice is None:
                await self._uow.commit()
                return False
            if invoice.status == InvoiceStatus.PAID:
                await self._uow.commit()
                return True
            if transfer_amount < invoice.amount:
                await self._uow.commit()
                return False
            if await self._repository.exists_by_transaction_id(transaction_id):
                await self._uow.commit()
                return False
            invoice.mark_paid(transaction_id, datetime.now(UTC))
            await self._repository.update(invoice)
            self._uow.track(invoice, aggregate_type="billing")
            await self._uow.commit()
            return True


__all__ = ["ProcessSePayWebhookCommandHandler"]
