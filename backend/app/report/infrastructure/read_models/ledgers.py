"""Bonus point and violation ledger report SQL projections."""

from __future__ import annotations

from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.report.application.dtos import ReportItemDto, ReportResponseDto

from .common import require_manager, user_summary_from_row


class LedgerReportReadModel:
    """Filterable bonus point and violation ledger report projections."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_bonus_points_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto:
        require_manager(principal)
        conditions = ["u.is_deleted = FALSE"]
        params: dict[str, object] = {}
        if month is not None:
            conditions.append(
                "EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :month"
            )
            params["month"] = month
        if year is not None:
            conditions.append(
                "EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :year"
            )
            params["year"] = year
        if start_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', bp.date)::date >= :start_date"
            )
            params["start_date"] = start_date
        if end_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', bp.date)::date <= :end_date"
            )
            params["end_date"] = end_date
        if keyword and keyword.strip():
            conditions.append("(u.name ILIKE :kw OR u.email ILIKE :kw)")
            params["kw"] = f"%{keyword.strip()}%"
        sql = text(
            f"""
            SELECT u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                   u.is_deleted, COALESCE(SUM(bp.points), 0), COUNT(bp.id)
            FROM users u
            JOIN bonus_points bp ON bp.user_id = u.id
            WHERE {" AND ".join(conditions)}
            GROUP BY u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                     u.is_deleted
            ORDER BY COALESCE(SUM(bp.points), 0) DESC
            """
        )
        rows = (await self._session.execute(sql, params)).all()
        items: list[ReportItemDto] = []
        for index, row in enumerate(rows):
            items.append(
                ReportItemDto(
                    rank=index + 1,
                    user=user_summary_from_row(row),
                    total_points=float(row[7]),
                    total_violations=0,
                    details_count=int(row[8]),
                )
            )
        return ReportResponseDto(items=items, month=month, year=year)

    async def get_violations_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto:
        require_manager(principal)
        conditions = ["u.is_deleted = FALSE"]
        params: dict[str, object] = {}
        if month is not None:
            conditions.append(
                "EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month"
            )
            params["month"] = month
        if year is not None:
            conditions.append(
                "EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year"
            )
            params["year"] = year
        if start_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', v.date)::date >= :start_date"
            )
            params["start_date"] = start_date
        if end_date is not None:
            conditions.append("timezone('Asia/Ho_Chi_Minh', v.date)::date <= :end_date")
            params["end_date"] = end_date
        if keyword and keyword.strip():
            conditions.append("(u.name ILIKE :kw OR u.email ILIKE :kw)")
            params["kw"] = f"%{keyword.strip()}%"
        sql = text(
            f"""
            SELECT u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                   u.is_deleted, COALESCE(SUM(v.weight_delta), 0), COUNT(v.id)
            FROM users u
            JOIN violations v ON v.user_id = u.id
            WHERE {" AND ".join(conditions)}
            GROUP BY u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                     u.is_deleted
            ORDER BY COALESCE(SUM(v.weight_delta), 0) DESC
            """
        )
        rows = (await self._session.execute(sql, params)).all()
        items: list[ReportItemDto] = []
        for index, row in enumerate(rows):
            items.append(
                ReportItemDto(
                    rank=index + 1,
                    user=user_summary_from_row(row),
                    total_points=0,
                    total_violations=int(row[7]),
                    details_count=int(row[8]),
                )
            )
        return ReportResponseDto(items=items, month=month, year=year)

    async def get_permission_requests_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto:
        require_manager(principal)
        conditions = ["u.is_deleted = FALSE"]
        params: dict[str, object] = {}
        if month is not None:
            conditions.append(
                "EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', pr.created_at)) = :month"
            )
            params["month"] = month
        if year is not None:
            conditions.append(
                "EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', pr.created_at)) = :year"
            )
            params["year"] = year
        if start_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', pr.created_at)::date >= :start_date"
            )
            params["start_date"] = start_date
        if end_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', pr.created_at)::date <= :end_date"
            )
            params["end_date"] = end_date
        if keyword and keyword.strip():
            conditions.append("(u.name ILIKE :kw OR u.email ILIKE :kw)")
            params["kw"] = f"%{keyword.strip()}%"
        sql = text(
            f"""
            SELECT u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                   u.is_deleted, COUNT(pr.id),
                   COUNT(*) FILTER (WHERE pr.status = 'SUBMITTED'),
                   COUNT(*) FILTER (WHERE pr.status = 'APPROVED'),
                   COUNT(*) FILTER (WHERE pr.status = 'REJECTED'),
                   COUNT(*) FILTER (WHERE pr.status = 'CANCELLED')
            FROM users u
            JOIN permission_requests pr ON pr.created_by = u.id
            WHERE {" AND ".join(conditions)}
            GROUP BY u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                     u.is_deleted
            ORDER BY COUNT(pr.id) DESC, u.id ASC
            """
        )
        rows = (await self._session.execute(sql, params)).all()
        items: list[ReportItemDto] = []
        for index, row in enumerate(rows):
            items.append(
                ReportItemDto(
                    rank=index + 1,
                    user=user_summary_from_row(row),
                    total_requests=int(row[7]),
                    details_count=int(row[7]),
                    status_breakdown={
                        "SUBMITTED": int(row[8]),
                        "APPROVED": int(row[9]),
                        "REJECTED": int(row[10]),
                        "CANCELLED": int(row[11]),
                    },
                )
            )
        return ReportResponseDto(items=items, month=month, year=year)


__all__ = ["LedgerReportReadModel"]
