"""Pure async SQL projections implementing expense public and read ports."""

from __future__ import annotations

from sqlalchemy import desc, extract, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.permissions import ExpensePermission
from app.core.principal import AuthPrincipal
from app.expense.application.ports import ExpenseReadPort
from app.expense.contracts import ExpenseQueryPort
from app.expense.domain.entity import ExpenseStatus
from app.expense.infrastructure.model import ExpenseModel
from app.expense.schemas import (
    ExpenseResponseDto,
    ExpenseSpenderDto,
    ExpenseSummaryResponseDto,
    ExpenseTeamDto,
)
from app.shared.domain.exceptions import ForbiddenError
from app.team.contracts import TeamQueryPort, TeamSummaryDto
from app.user.contracts import UserQueryPort, UserSummaryDto


class SqlExpenseQueryPort(ExpenseQueryPort, ExpenseReadPort):
    """Read-side SQL projections on a request-scoped ``AsyncSession``."""

    def __init__(
        self,
        session: AsyncSession,
        user_query: UserQueryPort,
        team_query: TeamQueryPort,
    ) -> None:
        self._session = session
        self._user_query = user_query
        self._team_query = team_query

    async def _to_dtos(
        self, models: list[ExpenseModel]
    ) -> list[ExpenseResponseDto]:
        spender_ids = sorted({model.spender_id for model in models})
        team_ids = sorted(
            {model.team_id for model in models if model.team_id is not None}
        )
        users = (
            await self._user_query.get_summaries_by_ids(spender_ids)
            if spender_ids
            else {}
        )
        teams = (
            await self._team_query.get_teams_by_ids(team_ids)
            if team_ids
            else {}
        )
        result: list[ExpenseResponseDto] = []
        for model in models:
            user_summary = users.get(model.spender_id)
            team_summary = teams.get(model.team_id) if model.team_id else None
            spender_dto = (
                ExpenseSpenderDto(
                    id=user_summary.id,
                    name=user_summary.name,
                    email=user_summary.email,
                )
                if user_summary is not None
                else None
            )
            team_dto = (
                ExpenseTeamDto(
                    id=team_summary.id, team_name=team_summary.team_name
                )
                if team_summary is not None
                else None
            )
            result.append(
                ExpenseResponseDto(
                    id=model.id,
                    expense_date=model.expense_date,
                    amount=model.amount,
                    description=model.description,
                    spender_id=model.spender_id,
                    fund_code=model.fund_code,
                    team_id=model.team_id,
                    status=ExpenseStatus(model.status),
                    payment_date=model.payment_date,
                    note=model.note,
                    created_at=model.created_at,
                    updated_at=model.updated_at,
                    spender=spender_dto,
                    team=team_dto,
                )
            )
        return result

    async def _to_single_dto(self, model: ExpenseModel) -> ExpenseResponseDto:
        user_summary: UserSummaryDto | None = await self._user_query.get_summary(
            model.spender_id
        )
        team_summary: TeamSummaryDto | None = None
        if model.team_id is not None:
            team_summary = await self._team_query.get_team(model.team_id)
        spender_dto = (
            ExpenseSpenderDto(
                id=user_summary.id,
                name=user_summary.name,
                email=user_summary.email,
            )
            if user_summary is not None
            else None
        )
        team_dto = (
            ExpenseTeamDto(
                id=team_summary.id, team_name=team_summary.team_name
            )
            if team_summary is not None
            else None
        )
        return ExpenseResponseDto(
            id=model.id,
            expense_date=model.expense_date,
            amount=model.amount,
            description=model.description,
            spender_id=model.spender_id,
            fund_code=model.fund_code,
            team_id=model.team_id,
            status=ExpenseStatus(model.status),
            payment_date=model.payment_date,
            note=model.note,
            created_at=model.created_at,
            updated_at=model.updated_at,
            spender=spender_dto,
            team=team_dto,
        )

    async def get_total_expenses(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        fund_code: str | None = None,
    ) -> int:
        if not principal.has_permission(ExpensePermission.READ_ALL):
            raise ForbiddenError(
                "Bạn không có quyền xem tổng chi tiêu quỹ"
            )
        conditions: list[ColumnElement[bool]] = [
            ExpenseModel.is_deleted.is_(False),
            extract("month", ExpenseModel.expense_date) == month,
            extract("year", ExpenseModel.expense_date) == year,
        ]
        if fund_code is not None:
            conditions.append(ExpenseModel.fund_code == fund_code)
        total = await self._session.scalar(
            select(func.coalesce(func.sum(ExpenseModel.amount), 0)).where(
                *conditions
            )
        )
        return int(total or 0)

    async def list_expenses(
        self,
        *,
        month: int | None,
        year: int | None,
        status: ExpenseStatus | None,
        spender_id: int | None,
        team_id: int | None,
        fund_code: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ExpenseResponseDto], int]:
        conditions: list[ColumnElement[bool]] = [
            ExpenseModel.is_deleted.is_(False)
        ]
        if month is not None:
            conditions.append(
                extract("month", ExpenseModel.expense_date) == month
            )
        if year is not None:
            conditions.append(
                extract("year", ExpenseModel.expense_date) == year
            )
        if status is not None:
            conditions.append(ExpenseModel.status == status.value)
        if spender_id is not None:
            conditions.append(ExpenseModel.spender_id == spender_id)
        if fund_code is not None:
            conditions.append(ExpenseModel.fund_code == fund_code)
        if team_id is not None:
            conditions.append(ExpenseModel.team_id == team_id)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    ExpenseModel.description.ilike(pattern),
                    ExpenseModel.note.ilike(pattern),
                )
            )
        total = int(
            await self._session.scalar(
                select(func.count(ExpenseModel.id)).where(*conditions)
            )
            or 0
        )
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        stmt = (
            select(ExpenseModel)
            .where(*conditions)
            .order_by(
                desc(ExpenseModel.expense_date),
                desc(ExpenseModel.created_at),
            )
            .offset((safe_page - 1) * safe_size)
            .limit(safe_size)
        )
        models = (await self._session.scalars(stmt)).all()
        return await self._to_dtos(list(models)), total

    async def get_expense_by_id(
        self, expense_id: str
    ) -> ExpenseResponseDto | None:
        stmt = select(ExpenseModel).where(
            ExpenseModel.id == expense_id,
            ExpenseModel.is_deleted.is_(False),
        )
        model = (await self._session.scalars(stmt)).first()
        if model is None:
            return None
        return await self._to_single_dto(model)

    async def get_expense_summary(
        self,
        *,
        month: int | None,
        year: int | None,
        spender_id: int | None,
        team_id: int | None,
        fund_code: str | None,
    ) -> ExpenseSummaryResponseDto:
        conditions: list[ColumnElement[bool]] = [
            ExpenseModel.is_deleted.is_(False)
        ]
        if month is not None:
            conditions.append(
                extract("month", ExpenseModel.expense_date) == month
            )
        if year is not None:
            conditions.append(
                extract("year", ExpenseModel.expense_date) == year
            )
        if spender_id is not None:
            conditions.append(ExpenseModel.spender_id == spender_id)
        if fund_code is not None:
            conditions.append(ExpenseModel.fund_code == fund_code)
        if team_id is not None:
            conditions.append(ExpenseModel.team_id == team_id)
        stmt = (
            select(
                ExpenseModel.status,
                func.coalesce(func.sum(ExpenseModel.amount), 0),
            )
            .where(*conditions)
            .group_by(ExpenseModel.status)
        )
        rows = (await self._session.execute(stmt)).all()
        total_paid = 0
        total_unpaid = 0
        for status_value, total_amount in rows:
            amount = int(total_amount)
            if status_value == ExpenseStatus.PAID.value:
                total_paid += amount
            elif status_value == ExpenseStatus.UNPAID.value:
                total_unpaid += amount
        return ExpenseSummaryResponseDto(
            total_paid=total_paid,
            total_unpaid=total_unpaid,
            total=total_paid + total_unpaid,
        )


__all__ = ["SqlExpenseQueryPort"]
