"""Async SQL repository for the ``duty`` aggregate."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, time

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.duty.application.ports import DutyReadPort, DutyRepositoryPort
from app.duty.domain.entity import CleaningDuty, DutyStatus
from app.duty.infrastructure.model import CleaningDutyModel


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class AsyncDutyRepository(DutyRepositoryPort, DutyReadPort):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, duty: CleaningDuty) -> CleaningDuty:
        model = CleaningDutyModel.from_entity(duty)
        self.session.add(model)
        await self.session.flush()
        if model.id is not None:
            duty.assign_id(model.id)
        return model.to_entity()

    async def update(self, duty: CleaningDuty) -> CleaningDuty:
        if duty.id is None:
            return await self.add(duty)
        model = await self.session.get(CleaningDutyModel, duty.id)
        if model is None:
            from app.shared.domain.exceptions import EntityNotFoundError

            raise EntityNotFoundError(
                "Ca trực nhật không tồn tại", details={"duty_id": duty.id}
            )
        model.duty_date = duty.duty_date
        model.start_time = duty.start_time
        model.end_time = duty.end_time
        model.team_id = list(duty.team_ids)
        model.meeting_id = duty.meeting_id
        model.status = duty.status.value
        model.responsible_ids = list(duty.responsible_ids)
        model.random_round = duty.random_round or 1
        model.checklist = list(duty.checklist)
        model.note = duty.note
        model.evidence_image_urls = list(duty.evidence_image_urls)
        model.submitted_by = duty.submitted_by
        model.submitted_at = duty.submitted_at
        model.rejection_reason = duty.rejection_reason
        model.approved_by = duty.approved_by
        model.approved_at = duty.approved_at
        model.rejected_by = duty.rejected_by
        model.rejected_at = duty.rejected_at
        model.updated_at = duty.updated_at
        await self.session.flush()
        return model.to_entity()

    async def delete(self, duty_id: int) -> bool:
        model = await self.session.get(CleaningDutyModel, duty_id)
        if model is None:
            return False
        await self.session.delete(model)
        await self.session.flush()
        return True

    async def get_by_id(self, duty_id: int) -> CleaningDuty | None:
        model = await self.session.get(CleaningDutyModel, duty_id)
        return model.to_entity() if model is not None else None

    async def get_by_meeting_id(self, meeting_id: int) -> list[CleaningDuty]:
        models = (
            await self.session.scalars(
                select(CleaningDutyModel)
                .where(CleaningDutyModel.meeting_id == meeting_id)
                .order_by(CleaningDutyModel.id.asc())
            )
        ).all()
        return [m.to_entity() for m in models]

    async def get_by_date_and_team(
        self, duty_date: date, team_ids: Sequence[int]
    ) -> CleaningDuty | None:
        target_ids = list(team_ids)
        stmt = select(CleaningDutyModel).where(
            CleaningDutyModel.duty_date == duty_date
        )
        if target_ids:
            stmt = stmt.where(
                or_(
                    *[
                        CleaningDutyModel.team_id.contains([tid])
                        for tid in target_ids
                    ]
                )
            )
        model = (await self.session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def get_by_date_range(
        self, start_date: date, end_date: date
    ) -> list[CleaningDuty]:
        models = (
            await self.session.scalars(
                select(CleaningDutyModel)
                .where(
                    CleaningDutyModel.duty_date >= start_date,
                    CleaningDutyModel.duty_date <= end_date,
                )
                .order_by(
                    CleaningDutyModel.duty_date.asc(),
                    CleaningDutyModel.id.asc(),
                )
            )
        ).all()
        return [m.to_entity() for m in models]

    async def list_pending_overdue(
        self, reference_date: date, reference_time: time
    ) -> list[CleaningDuty]:
        models = (
            await self.session.scalars(
                select(CleaningDutyModel).where(
                    CleaningDutyModel.duty_date == reference_date,
                    CleaningDutyModel.status.in_(
                        [DutyStatus.PENDING.value, DutyStatus.REJECTED.value]
                    ),
                )
            )
        ).all()
        return [m.to_entity() for m in models]

    async def list_by_date(
        self, target_date: date
    ) -> list[CleaningDuty]:
        models = (
            await self.session.scalars(
                select(CleaningDutyModel)
                .where(CleaningDutyModel.duty_date == target_date)
                .order_by(CleaningDutyModel.id.asc())
            )
        ).all()
        return [m.to_entity() for m in models]

    async def get_duty(self, duty_id: int) -> CleaningDuty | None:
        return await self.get_by_id(duty_id)

    async def list_duties(
        self,
        *,
        start_date: date | None,
        end_date: date | None,
        team_id: int | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[CleaningDuty], int]:
        stmt = select(CleaningDutyModel)
        if start_date is not None:
            stmt = stmt.where(CleaningDutyModel.duty_date >= start_date)
        if end_date is not None:
            stmt = stmt.where(CleaningDutyModel.duty_date <= end_date)
        if team_id is not None:
            stmt = stmt.where(CleaningDutyModel.team_id.contains([team_id]))
        if status:
            stmt = stmt.where(CleaningDutyModel.status == status)
        else:
            stmt = stmt.where(
                CleaningDutyModel.status.in_(
                    [
                        DutyStatus.COMPLETED.value,
                        DutyStatus.VIOLATED.value,
                        DutyStatus.CANCELLED.value,
                    ]
                )
            )
        total = int(
            await self.session.scalar(
                select(func.count()).select_from(stmt.subquery())
            )
            or 0
        )
        safe_page = max(1, page)
        safe_size = max(1, page_size)
        stmt = (
            stmt.order_by(
                desc(CleaningDutyModel.duty_date), desc(CleaningDutyModel.id)
            )
            .offset((safe_page - 1) * safe_size)
            .limit(safe_size)
        )
        models = (await self.session.scalars(stmt)).all()
        return [m.to_entity() for m in models], total

    async def list_all_duties(self) -> list[CleaningDuty]:
        models = (
            await self.session.scalars(
                select(CleaningDutyModel).order_by(
                    desc(CleaningDutyModel.duty_date), desc(CleaningDutyModel.id)
                )
            )
        ).all()
        return [m.to_entity() for m in models]

    async def list_active_by_meeting(self, meeting_id: int) -> list[CleaningDuty]:
        models = (
            await self.session.scalars(
                select(CleaningDutyModel)
                .where(
                    CleaningDutyModel.meeting_id == meeting_id,
                    CleaningDutyModel.status != DutyStatus.CANCELLED.value,
                )
                .order_by(CleaningDutyModel.id.asc())
            )
        ).all()
        return [m.to_entity() for m in models]

    async def get_team_round_info(self, team_id: int) -> tuple[int, set[int]]:
        models = (
            await self.session.scalars(
                select(CleaningDutyModel).where(
                    CleaningDutyModel.team_id.contains([team_id]),
                    CleaningDutyModel.status != DutyStatus.CANCELLED.value,
                )
            )
        ).all()
        if not models:
            return 1, set()
        max_round = max((m.random_round or 1 for m in models), default=1)
        served_ids: set[int] = set()
        for model in models:
            if (model.random_round or 1) != max_round or not model.responsible_ids:
                continue
            if model.status in (
                DutyStatus.REJECTED.value,
                DutyStatus.VIOLATED.value,
            ):
                continue
            rejected_user_ids = {
                item.assignee_id
                for item in (model.checklist or [])
                if item.assignee_id is not None and item.status == "REJECTED"
            }
            for uid in model.responsible_ids:
                if uid not in rejected_user_ids:
                    served_ids.add(uid)
        return max_round, served_ids


__all__ = ["AsyncDutyRepository"]
