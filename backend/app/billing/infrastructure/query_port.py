"""Pure async SQL projections implementing billing public and read ports."""

from __future__ import annotations

from datetime import date

from sqlalchemy import desc, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.billing.application.ports import InvoiceReadPort
from app.billing.contracts import (
    BillingQueryPort,
    InvoiceSummaryDto,
)
from app.billing.domain.entity import InvoiceStatus
from app.billing.infrastructure.model import InvoiceModel
from app.billing.schemas import (
    BillingSummaryDto,
    InvoiceResponseDto,
    InvoiceTeamInfoDto,
)
from app.core.permissions import BillingPermission
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import ForbiddenError
from app.team.contracts import TeamQueryPort, TeamSummaryDto
from app.user.contracts import UserQueryPort, UserSummaryDto


class SqlBillingQueryPort(BillingQueryPort, InvoiceReadPort):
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

    async def _to_dtos(self, models: list[InvoiceModel]) -> list[InvoiceResponseDto]:
        user_ids = sorted({model.user_id for model in models})
        team_ids = sorted(
            {model.team_id for model in models if model.team_id is not None}
        )
        users = (
            await self._user_query.get_summaries_by_ids(user_ids)
            if user_ids
            else {}
        )
        teams = (
            await self._team_query.get_teams_by_ids(team_ids)
            if team_ids
            else {}
        )
        result: list[InvoiceResponseDto] = []
        for model in models:
            entity = model.to_entity()
            user_summary = users.get(entity.user_id)
            team_summary = teams.get(entity.team_id) if entity.team_id else None
            if user_summary is not None:
                entity.user_name = user_summary.name
            if team_summary is not None:
                entity.team_name = team_summary.team_name
            team_dto = (
                InvoiceTeamInfoDto(
                    id=team_summary.id, team_name=team_summary.team_name
                )
                if team_summary is not None
                else None
            )
            result.append(InvoiceResponseDto.from_domain(entity, team_dto))
        return result

    async def _to_single_dto(self, model: InvoiceModel) -> InvoiceResponseDto:
        entity = model.to_entity()
        user_summary: UserSummaryDto | None = await self._user_query.get_summary(
            entity.user_id
        )
        team_summary: TeamSummaryDto | None = None
        if entity.team_id is not None:
            team_summary = await self._team_query.get_team(entity.team_id)
        if user_summary is not None:
            entity.user_name = user_summary.name
        if team_summary is not None:
            entity.team_name = team_summary.team_name
        team_dto = (
            InvoiceTeamInfoDto(
                id=team_summary.id, team_name=team_summary.team_name
            )
            if team_summary is not None
            else None
        )
        return InvoiceResponseDto.from_domain(entity, team_dto)

    async def list_invoices_for_actor(
        self,
        principal: AuthPrincipal,
        user_id: int | None = None,
        month: int | None = None,
        year: int | None = None,
    ) -> list[InvoiceSummaryDto]:
        can_read_all = principal.has_permission(BillingPermission.READ_ALL)
        if user_id is not None and not can_read_all:
            principal.require_user_resource_access(
                user_id,
                manage_permission=BillingPermission.READ_ALL,
                message="Bạn không có quyền xem hóa đơn của người dùng khác",
            )
        target_user_id = user_id
        if target_user_id is None and not can_read_all:
            if principal.id is None:
                raise ForbiddenError("Không xác định được người dùng hiện tại")
            target_user_id = principal.id

        conditions: list[ColumnElement[bool]] = [
            InvoiceModel.is_deleted.is_(False)
        ]
        if target_user_id is not None:
            conditions.append(InvoiceModel.user_id == target_user_id)
        if month is not None:
            conditions.append(extract("month", InvoiceModel.billing_period) == month)
        if year is not None:
            conditions.append(extract("year", InvoiceModel.billing_period) == year)
        stmt = (
            select(InvoiceModel)
            .where(*conditions)
            .order_by(desc(InvoiceModel.billing_period), desc(InvoiceModel.id))
            .limit(200)
        )
        models = (await self._session.scalars(stmt)).all()
        return [
            InvoiceSummaryDto(
                id=model.id,
                user_id=model.user_id,
                fund_code=model.fund_code,
                amount=model.amount,
                status=model.status,
                billing_period=model.billing_period,
            )
            for model in models
        ]

    async def list_my_invoices(self, user_id: int) -> list[InvoiceResponseDto]:
        stmt = (
            select(InvoiceModel)
            .where(
                InvoiceModel.user_id == user_id,
                InvoiceModel.is_deleted.is_(False),
            )
            .options(selectinload(InvoiceModel.items))
            .order_by(desc(InvoiceModel.created_at))
        )
        models = (await self._session.scalars(stmt)).all()
        return await self._to_dtos(list(models))

    async def list_invoices(
        self,
        *,
        user_id: int | None,
        team_id: int | None,
        fund_code: str | None,
        status: str | None,
        billing_period: date | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[InvoiceResponseDto], int]:
        conditions: list[ColumnElement[bool]] = [
            InvoiceModel.is_deleted.is_(False)
        ]
        if user_id is not None:
            conditions.append(InvoiceModel.user_id == user_id)
        if team_id is not None:
            conditions.append(InvoiceModel.team_id == team_id)
        if fund_code is not None:
            conditions.append(InvoiceModel.fund_code == fund_code)
        if status is not None:
            conditions.append(InvoiceModel.status == status)
        if billing_period is not None:
            conditions.append(InvoiceModel.billing_period == billing_period)
        if search and search.strip():
            conditions.append(
                InvoiceModel.reference_code.ilike(f"%{search.strip()}%")
            )
        total = int(
            await self._session.scalar(
                select(func.count(InvoiceModel.id)).where(*conditions)
            )
            or 0
        )
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        stmt = (
            select(InvoiceModel)
            .where(*conditions)
            .options(selectinload(InvoiceModel.items))
            .order_by(desc(InvoiceModel.created_at))
            .offset((safe_page - 1) * safe_size)
            .limit(safe_size)
        )
        models = (await self._session.scalars(stmt)).all()
        return await self._to_dtos(list(models)), total

    async def get_invoice_by_id(
        self, invoice_id: int
    ) -> InvoiceResponseDto | None:
        stmt = (
            select(InvoiceModel)
            .where(
                InvoiceModel.id == invoice_id,
                InvoiceModel.is_deleted.is_(False),
            )
            .options(selectinload(InvoiceModel.items))
        )
        model = (await self._session.scalars(stmt)).first()
        if model is None:
            return None
        return await self._to_single_dto(model)

    async def get_billing_matrix(
        self,
        start_date: date,
        end_date: date,
        user_ids: list[int] | None,
    ) -> list[InvoiceResponseDto]:
        conditions: list[ColumnElement[bool]] = [
            InvoiceModel.is_deleted.is_(False),
            InvoiceModel.billing_period >= start_date,
            InvoiceModel.billing_period <= end_date,
        ]
        if user_ids:
            conditions.append(InvoiceModel.user_id.in_(user_ids))
        stmt = (
            select(InvoiceModel)
            .where(*conditions)
            .options(selectinload(InvoiceModel.items))
            .order_by(InvoiceModel.user_id, InvoiceModel.billing_period)
        )
        models = (await self._session.scalars(stmt)).all()
        return await self._to_dtos(list(models))

    async def get_billing_summary(
        self,
        *,
        billing_period: date | None,
        team_id: int | None,
        fund_code: str | None,
        user_id: int | None,
    ) -> BillingSummaryDto:
        conditions: list[ColumnElement[bool]] = [
            InvoiceModel.is_deleted.is_(False)
        ]
        if billing_period is not None:
            conditions.append(InvoiceModel.billing_period == billing_period)
        if fund_code is not None:
            conditions.append(InvoiceModel.fund_code == fund_code)
        if team_id is not None:
            conditions.append(InvoiceModel.team_id == team_id)
        if user_id is not None:
            conditions.append(InvoiceModel.user_id == user_id)
        stmt = (
            select(
                InvoiceModel.status,
                func.coalesce(func.sum(InvoiceModel.amount), 0),
            )
            .where(*conditions)
            .group_by(InvoiceModel.status)
        )
        rows = (await self._session.execute(stmt)).all()
        total_amount = 0
        paid_amount = 0
        unpaid_amount = 0
        for status_value, total_amt in rows:
            amount = int(total_amt)
            if status_value == InvoiceStatus.PAID.value:
                paid_amount += amount
            elif status_value == InvoiceStatus.PENDING.value:
                unpaid_amount += amount
            total_amount += amount
        return BillingSummaryDto(
            total_amount=total_amount,
            paid_amount=paid_amount,
            unpaid_amount=unpaid_amount,
        )


__all__ = ["SqlBillingQueryPort"]
