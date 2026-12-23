"""UpdateExpenseCommandHandler — edit an outgoing expense invoice."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.expense.application.ports import ExpenseReadPort, ExpenseRepositoryPort
from app.expense.schemas import ExpenseInvoiceUpdate, ExpenseResponseDto
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class UpdateExpenseCommandHandler:
    def __init__(
        self,
        repository: ExpenseRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        team_query: TeamQueryPort,
        read_port: ExpenseReadPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._user_query = user_query
        self._team_query = team_query
        self._read_port = read_port

    async def execute(
        self,
        expense_id: str,
        data: ExpenseInvoiceUpdate,
        actor: AuthPrincipal,
    ) -> ExpenseResponseDto:
        if data.spender_id is not None:
            user = await self._user_query.get_summary(data.spender_id)
            if user is None:
                raise ValidationDomainError(
                    f"Người chi với ID {data.spender_id} không tồn tại",
                    details={"spender_id": data.spender_id},
                )
        if data.team_id is not None:
            team = await self._team_query.get_team(data.team_id)
            if team is None:
                raise ValidationDomainError(
                    f"Nhóm với ID {data.team_id} không tồn tại",
                    details={"team_id": data.team_id},
                )
        async with self._uow:
            expense = await self._repository.get_by_id(expense_id)
            if expense is None:
                raise EntityNotFoundError(
                    "Không tìm thấy hóa đơn xuất ra",
                    details={"expense_id": expense_id},
                )
            expense.apply_update(
                expense_date=data.expense_date,
                amount=data.amount,
                description=data.description,
                spender_id=data.spender_id,
                fund_code=data.fund_code,
                team_id=data.team_id,
                status=data.status,
                payment_date=data.payment_date,
                note=data.note,
                actor_id=actor.actor_id,
            )
            await self._repository.update(expense)
            self._uow.track(expense, aggregate_type="expense")
            await self._uow.commit()
        dto = await self._read_port.get_expense_by_id(expense_id)
        if dto is None:
            raise EntityNotFoundError(
                "Lỗi khi cập nhật hóa đơn xuất ra",
                details={"expense_id": expense_id},
            )
        return dto


__all__ = ["UpdateExpenseCommandHandler"]
