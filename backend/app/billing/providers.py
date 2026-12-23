"""Dishka provider for the ``billing`` module (Tier 8)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.application.commands import (
    CreateInvoiceCommandHandler,
    DeleteInvoiceCommandHandler,
    GenerateViolationInvoicesCommandHandler,
    ProcessSePayWebhookCommandHandler,
    UpdateInvoiceCommandHandler,
    UpdateInvoiceStatusCommandHandler,
)
from app.billing.application.event_handlers import OnInvoiceNotificationHandler
from app.billing.application.ports import (
    InvoiceReadPort,
    InvoiceRepositoryPort,
    NotificationDedupPort,
)
from app.billing.application.queries import (
    GetBillingMatrixQueryHandler,
    GetBillingSummaryQueryHandler,
    GetInvoiceByIdQueryHandler,
    ListInvoicesQueryHandler,
    ListMyInvoicesQueryHandler,
)
from app.billing.contracts import BillingQueryPort
from app.billing.infrastructure.query_port import SqlBillingQueryPort
from app.billing.infrastructure.repository import AsyncInvoiceRepository
from app.billing.infrastructure.storage import SqlNotificationDedupAdapter
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort
from app.violation.contracts import ViolationQueryPort


class BillingProvider(Provider):
    """Wires billing repositories, projections, handlers and outbox consumer."""

    @provide(scope=Scope.REQUEST)
    def invoice_repository(
        self, session: AsyncSession
    ) -> AsyncInvoiceRepository:
        return AsyncInvoiceRepository(session)

    @provide(scope=Scope.REQUEST)
    def invoice_repository_port(
        self, repository: AsyncInvoiceRepository
    ) -> InvoiceRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_billing_query_port(
        self,
        session: AsyncSession,
        user_query: UserQueryPort,
        team_query: TeamQueryPort,
    ) -> SqlBillingQueryPort:
        return SqlBillingQueryPort(session, user_query, team_query)

    @provide(scope=Scope.REQUEST)
    def billing_query_port(self, port: SqlBillingQueryPort) -> BillingQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def invoice_read_port(self, port: SqlBillingQueryPort) -> InvoiceReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def notification_dedup(
        self, session: AsyncSession
    ) -> NotificationDedupPort:
        return SqlNotificationDedupAdapter(session)

    @provide(scope=Scope.REQUEST)
    def create_invoice_handler(
        self,
        repository_port: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
        read_port: InvoiceReadPort,
    ) -> CreateInvoiceCommandHandler:
        return CreateInvoiceCommandHandler(repository_port, uow, read_port)

    @provide(scope=Scope.REQUEST)
    def generate_violation_invoices_handler(
        self,
        repository_port: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
        violation_query: ViolationQueryPort,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        read_port: InvoiceReadPort,
    ) -> GenerateViolationInvoicesCommandHandler:
        return GenerateViolationInvoicesCommandHandler(
            repository_port,
            uow,
            violation_query,
            team_query,
            user_query,
            read_port,
        )

    @provide(scope=Scope.REQUEST)
    def update_invoice_handler(
        self,
        repository_port: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
        read_port: InvoiceReadPort,
    ) -> UpdateInvoiceCommandHandler:
        return UpdateInvoiceCommandHandler(repository_port, uow, read_port)

    @provide(scope=Scope.REQUEST)
    def update_invoice_status_handler(
        self,
        repository_port: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
        read_port: InvoiceReadPort,
    ) -> UpdateInvoiceStatusCommandHandler:
        return UpdateInvoiceStatusCommandHandler(
            repository_port, uow, read_port
        )

    @provide(scope=Scope.REQUEST)
    def process_sepay_webhook_handler(
        self,
        repository_port: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> ProcessSePayWebhookCommandHandler:
        return ProcessSePayWebhookCommandHandler(repository_port, uow)

    @provide(scope=Scope.REQUEST)
    def delete_invoice_handler(
        self,
        repository_port: InvoiceRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> DeleteInvoiceCommandHandler:
        return DeleteInvoiceCommandHandler(repository_port, uow)

    @provide(scope=Scope.REQUEST)
    def list_my_invoices_handler(
        self, read_port: InvoiceReadPort
    ) -> ListMyInvoicesQueryHandler:
        return ListMyInvoicesQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def list_invoices_handler(
        self, read_port: InvoiceReadPort
    ) -> ListInvoicesQueryHandler:
        return ListInvoicesQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_invoice_by_id_handler(
        self, read_port: InvoiceReadPort
    ) -> GetInvoiceByIdQueryHandler:
        return GetInvoiceByIdQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_billing_matrix_handler(
        self, read_port: InvoiceReadPort
    ) -> GetBillingMatrixQueryHandler:
        return GetBillingMatrixQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_billing_summary_handler(
        self, read_port: InvoiceReadPort
    ) -> GetBillingSummaryQueryHandler:
        return GetBillingSummaryQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def on_invoice_notification_handler(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> OnInvoiceNotificationHandler:
        return OnInvoiceNotificationHandler(user_query, dispatcher, dedup)


__all__ = ["BillingProvider"]
