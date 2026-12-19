"""Dishka provider for the ``expense`` module (Tier 8)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.expense.application.commands import (
    CreateExpenseCommandHandler,
    DeleteExpenseCommandHandler,
    UpdateExpenseCommandHandler,
    UpdateExpenseStatusCommandHandler,
)
from app.expense.application.ports import (
    ExpenseReadPort,
    ExpenseRepositoryPort,
)
from app.expense.application.queries import (
    GetExpenseByIdQueryHandler,
    GetExpenseSummaryQueryHandler,
    ListExpensesQueryHandler,
)
from app.expense.contracts import ExpenseQueryPort
from app.expense.infrastructure.query_port import SqlExpenseQueryPort
from app.expense.infrastructure.repository import AsyncExpenseRepository
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class ExpenseProvider(Provider):
    """Wires expense repository, projections and CQRS handlers."""

    @provide(scope=Scope.REQUEST)
    def expense_repository(
        self, session: AsyncSession
    ) -> AsyncExpenseRepository:
        return AsyncExpenseRepository(session)

    @provide(scope=Scope.REQUEST)
    def expense_repository_port(
        self, repository: AsyncExpenseRepository
    ) -> ExpenseRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_expense_query_port(
        self,
        session: AsyncSession,
        user_query: UserQueryPort,
        team_query: TeamQueryPort,
    ) -> SqlExpenseQueryPort:
        return SqlExpenseQueryPort(session, user_query, team_query)

    @provide(scope=Scope.REQUEST)
    def expense_query_port(
        self, port: SqlExpenseQueryPort
    ) -> ExpenseQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def expense_read_port(self, port: SqlExpenseQueryPort) -> ExpenseReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def create_expense_handler(
        self,
        repository_port: ExpenseRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        team_query: TeamQueryPort,
        read_port: ExpenseReadPort,
    ) -> CreateExpenseCommandHandler:
        return CreateExpenseCommandHandler(
            repository_port, uow, user_query, team_query, read_port
        )

    @provide(scope=Scope.REQUEST)
    def update_expense_handler(
        self,
        repository_port: ExpenseRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        team_query: TeamQueryPort,
        read_port: ExpenseReadPort,
    ) -> UpdateExpenseCommandHandler:
        return UpdateExpenseCommandHandler(
            repository_port, uow, user_query, team_query, read_port
        )

    @provide(scope=Scope.REQUEST)
    def update_expense_status_handler(
        self,
        repository_port: ExpenseRepositoryPort,
        uow: AsyncUnitOfWork,
        read_port: ExpenseReadPort,
    ) -> UpdateExpenseStatusCommandHandler:
        return UpdateExpenseStatusCommandHandler(
            repository_port, uow, read_port
        )

    @provide(scope=Scope.REQUEST)
    def delete_expense_handler(
        self,
        repository_port: ExpenseRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> DeleteExpenseCommandHandler:
        return DeleteExpenseCommandHandler(repository_port, uow)

    @provide(scope=Scope.REQUEST)
    def list_expenses_handler(
        self, read_port: ExpenseReadPort
    ) -> ListExpensesQueryHandler:
        return ListExpensesQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_expense_by_id_handler(
        self, read_port: ExpenseReadPort
    ) -> GetExpenseByIdQueryHandler:
        return GetExpenseByIdQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_expense_summary_handler(
        self, read_port: ExpenseReadPort
    ) -> GetExpenseSummaryQueryHandler:
        return GetExpenseSummaryQueryHandler(read_port)


__all__ = ["ExpenseProvider"]
