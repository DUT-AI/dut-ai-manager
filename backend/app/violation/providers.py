"""Dishka provider for the ``violation`` module (Tier 7)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.meeting.contracts import MeetingQueryPort
from app.permission_request.contracts import PermissionQueryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.user.contracts import UserMonthlyStatsPort, UserQueryPort
from app.violation.application.commands import (
    BulkWaiveViolationsCommandHandler,
    CreateViolationChargeCommandHandler,
    WaiveViolationCommandHandler,
)
from app.violation.application.event_handlers import (
    OnViolationNotificationHandler,
    OnViolationSourceDetectedHandler,
)
from app.violation.application.ports import (
    ViolationReadPort,
    ViolationRepositoryPort,
)
from app.violation.application.queries import (
    GetUserViolationBalanceQueryHandler,
    GetViolationSummaryQueryHandler,
    ListViolationsQueryHandler,
)
from app.violation.contracts import ViolationQueryPort
from app.violation.infrastructure.query_port import SqlViolationQueryPort
from app.violation.infrastructure.repository import AsyncViolationRepository


class ViolationProvider(Provider):
    """Wires violation ledger repositories, ports, handlers and consumers."""

    @provide(scope=Scope.REQUEST)
    def violation_repository(
        self, session: AsyncSession
    ) -> AsyncViolationRepository:
        return AsyncViolationRepository(session)

    @provide(scope=Scope.REQUEST)
    def violation_repository_port(
        self, repository: AsyncViolationRepository
    ) -> ViolationRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_violation_query_port(
        self, session: AsyncSession
    ) -> SqlViolationQueryPort:
        return SqlViolationQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def violation_query_port(
        self, port: SqlViolationQueryPort
    ) -> ViolationQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def violation_read_port(
        self, port: SqlViolationQueryPort
    ) -> ViolationReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def create_violation_charge_handler(
        self,
        repository_port: ViolationRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
    ) -> CreateViolationChargeCommandHandler:
        return CreateViolationChargeCommandHandler(
            repository_port, uow, monthly_stats
        )

    @provide(scope=Scope.REQUEST)
    def waive_violation_handler(
        self,
        repository_port: ViolationRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
    ) -> WaiveViolationCommandHandler:
        return WaiveViolationCommandHandler(
            repository_port, uow, monthly_stats
        )

    @provide(scope=Scope.REQUEST)
    def bulk_waive_violations_handler(
        self,
        repository_port: ViolationRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
    ) -> BulkWaiveViolationsCommandHandler:
        return BulkWaiveViolationsCommandHandler(
            repository_port, uow, monthly_stats
        )

    @provide(scope=Scope.REQUEST)
    def list_violations_handler(
        self,
        read_port: ViolationReadPort,
        user_query: UserQueryPort,
    ) -> ListViolationsQueryHandler:
        return ListViolationsQueryHandler(read_port, user_query=user_query)

    @provide(scope=Scope.REQUEST)
    def get_violation_summary_handler(
        self, read_port: ViolationReadPort
    ) -> GetViolationSummaryQueryHandler:
        return GetViolationSummaryQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_user_violation_balance_handler(
        self, query_port: ViolationQueryPort
    ) -> GetUserViolationBalanceQueryHandler:
        return GetUserViolationBalanceQueryHandler(query_port)

    @provide(scope=Scope.REQUEST)
    def on_violation_source_detected_handler(
        self,
        repository_port: ViolationRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
        permission_query: PermissionQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> OnViolationSourceDetectedHandler:
        return OnViolationSourceDetectedHandler(
            repository_port,
            uow,
            monthly_stats,
            permission_query,
            meeting_query,
        )

    @provide(scope=Scope.REQUEST)
    def on_violation_notification_handler(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> OnViolationNotificationHandler:
        return OnViolationNotificationHandler(user_query, dispatcher)


__all__ = ["ViolationProvider"]
