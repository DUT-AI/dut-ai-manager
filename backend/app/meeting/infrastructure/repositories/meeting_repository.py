"""Async write/read repository for the ``Meeting`` aggregate (T004)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import AttendanceStatus
from app.meeting.infrastructure.model import MeetingModel, MeetingParticipantModel
from app.shared.domain.datetime_types import VN_TZ, ensure_utc


def _day_bounds_utc(target_date: date) -> tuple[datetime, datetime]:
    """Return ``[VN midnight, next VN midnight)`` expressed in UTC."""
    day_start = datetime.combine(target_date, time.min, tzinfo=VN_TZ).astimezone(UTC)
    return day_start, day_start + timedelta(days=1)


def _apply_participant_fields(
    model: MeetingParticipantModel, participant: MeetingParticipant
) -> None:
    model.role = participant.role.value
    model.attendance_status = participant.attendance_status.value
    model.punctuality_status = participant.punctuality_status.value
    model.check_in_method = (
        participant.check_in_method.value
        if participant.check_in_method is not None
        else None
    )
    model.is_manual_override = participant.is_manual_override
    model.check_in_at = participant.check_in_at
    model.check_out_at = participant.check_out_at
    model.link_image = participant.link_image
    model.check_in_event_id = participant.check_in_event_id
    model.check_out_event_id = participant.check_out_event_id
    model.has_excused_absence = participant.has_excused_absence
    model.excused_late_until = participant.excused_late_until


class AsyncMeetingRepository(MeetingRepositoryPort):
    """Async SQLAlchemy adapter for meeting aggregate persistence."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _load_model(
        self, meeting_id: int, *, for_update: bool = False
    ) -> MeetingModel | None:
        stmt = (
            select(MeetingModel)
            .where(MeetingModel.id == meeting_id)
            .options(selectinload(MeetingModel.participants))
        )
        if for_update:
            stmt = stmt.with_for_update(of=MeetingModel)
        return (await self._session.scalars(stmt)).first()

    async def add(self, meeting: Meeting) -> Meeting:
        model = MeetingModel.from_entity(meeting)
        self._session.add(model)
        await self._session.flush()

        meeting.id = model.id
        meeting.created_at = model.created_at
        meeting.updated_at = model.updated_at
        for participant in meeting.participants:
            participant.meeting_id = model.id
            participant_model = MeetingParticipantModel.from_entity(participant)
            participant_model.meeting_id = model.id
            self._session.add(participant_model)
        await self._session.flush()

        persisted = await self._load_model(model.id)
        if persisted is not None:
            by_user = {p.user_id: p for p in persisted.participants}
            for participant in meeting.participants:
                stored = by_user.get(participant.user_id)
                if stored is not None:
                    participant.id = stored.id
                    participant.meeting_id = stored.meeting_id
                    participant.created_at = stored.created_at
                    participant.updated_at = stored.updated_at
        return meeting

    async def save(self, meeting: Meeting) -> Meeting:
        if meeting.id is None:
            return await self.add(meeting)

        model = await self._load_model(meeting.id)
        if model is None:
            return await self.add(meeting)

        model.title = meeting.title
        model.content = meeting.content
        model.start_time = meeting.start_time
        model.end_time = meeting.end_time
        model.require_check_in = meeting.require_check_in
        model.enable_evaluation = meeting.enable_evaluation
        model.evaluation_deadline = meeting.evaluation_deadline
        model.version = meeting.version
        model.created_by = meeting.created_by
        model.updated_by = meeting.updated_by

        existing = {participant.user_id: participant for participant in model.participants}
        desired_ids = {participant.user_id for participant in meeting.participants}

        for user_id, participant_model in existing.items():
            if user_id not in desired_ids:
                await self._session.delete(participant_model)
                model.participants.remove(participant_model)

        for participant in meeting.participants:
            participant.meeting_id = model.id
            participant_model = existing.get(participant.user_id)
            if participant_model is None:
                participant_model = MeetingParticipantModel.from_entity(participant)
                participant_model.meeting_id = model.id
                self._session.add(participant_model)
                model.participants.append(participant_model)
            else:
                _apply_participant_fields(participant_model, participant)
                if participant.id is not None:
                    participant_model.id = participant.id

        await self._session.flush()
        by_user = {p.user_id: p for p in model.participants}
        for participant in meeting.participants:
            stored = by_user.get(participant.user_id)
            if stored is not None:
                participant.id = stored.id
                participant.meeting_id = stored.meeting_id
                participant.created_at = stored.created_at
                participant.updated_at = stored.updated_at
        meeting.updated_at = model.updated_at
        return meeting

    async def delete(self, meeting_id: int) -> bool:
        model = await self._load_model(meeting_id)
        if model is None:
            return False
        await self._session.delete(model)
        await self._session.flush()
        return True

    async def get_by_id(
        self, meeting_id: int, *, for_update: bool = False
    ) -> Meeting | None:
        model = await self._load_model(meeting_id, for_update=for_update)
        return model.to_entity() if model is not None else None

    async def get_by_ids_for_update(
        self, meeting_ids: Sequence[int]
    ) -> dict[int, Meeting]:
        ordered_ids = sorted({int(meeting_id) for meeting_id in meeting_ids})
        locked: dict[int, Meeting] = {}
        for meeting_id in ordered_ids:
            model = await self._load_model(meeting_id, for_update=True)
            if model is not None:
                locked[meeting_id] = model.to_entity()
        return locked

    async def list_paged(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        start_date: date | None = None,
        end_date: date | None = None,
        all_records: bool = False,
    ) -> tuple[list[Meeting], int]:
        conditions = []
        if start_date is not None:
            start_bound, _ = _day_bounds_utc(start_date)
            conditions.append(MeetingModel.start_time >= start_bound)
        if end_date is not None:
            _, end_bound = _day_bounds_utc(end_date)
            conditions.append(MeetingModel.start_time < end_bound)

        base = select(MeetingModel).where(*conditions)
        if all_records:
            stmt = (
                base.order_by(MeetingModel.start_time.desc())
                .options(selectinload(MeetingModel.participants))
            )
            models = (await self._session.scalars(stmt)).unique().all()
            return [model.to_entity() for model in models], len(models)

        total_stmt = select(func.count(MeetingModel.id)).where(*conditions)
        total = int((await self._session.scalar(total_stmt)) or 0)
        offset = (page - 1) * page_size
        stmt = (
            base.order_by(MeetingModel.start_time.desc())
            .offset(offset)
            .limit(page_size)
            .options(selectinload(MeetingModel.participants))
        )
        models = (await self._session.scalars(stmt)).unique().all()
        return [model.to_entity() for model in models], total

    async def list_upcoming(
        self, start_threshold: datetime, limit: int = 50
    ) -> list[Meeting]:
        stmt = (
            select(MeetingModel)
            .where(MeetingModel.start_time >= ensure_utc(start_threshold))
            .order_by(MeetingModel.start_time.asc())
            .limit(limit)
            .options(selectinload(MeetingModel.participants))
        )
        models = (await self._session.scalars(stmt)).unique().all()
        return [model.to_entity() for model in models]

    async def list_by_date(self, target_date: date) -> list[Meeting]:
        day_start, day_end = _day_bounds_utc(target_date)
        stmt = (
            select(MeetingModel)
            .where(
                MeetingModel.start_time >= day_start,
                MeetingModel.start_time < day_end,
            )
            .order_by(MeetingModel.start_time.asc())
            .options(selectinload(MeetingModel.participants))
        )
        models = (await self._session.scalars(stmt)).unique().all()
        return [model.to_entity() for model in models]

    async def list_for_evaluation_deadline(
        self, start_bound: datetime, end_bound: datetime
    ) -> list[Meeting]:
        stmt = (
            select(MeetingModel)
            .where(
                MeetingModel.enable_evaluation.is_(True),
                MeetingModel.end_time >= ensure_utc(start_bound),
                MeetingModel.end_time <= ensure_utc(end_bound),
            )
            .options(selectinload(MeetingModel.participants))
        )
        models = (await self._session.scalars(stmt)).unique().all()
        return [model.to_entity() for model in models]

    async def count_concurrent_participants(
        self,
        start_time: datetime,
        end_time: datetime,
        exclude_meeting_id: int | None = None,
    ) -> int:
        stmt = (
            select(func.count(MeetingParticipantModel.id))
            .select_from(MeetingParticipantModel)
            .join(MeetingModel, MeetingModel.id == MeetingParticipantModel.meeting_id)
            .where(
                MeetingModel.start_time < ensure_utc(end_time),
                MeetingModel.end_time > ensure_utc(start_time),
            )
        )
        if exclude_meeting_id is not None:
            stmt = stmt.where(MeetingModel.id != exclude_meeting_id)
        return int((await self._session.scalar(stmt)) or 0)

    async def count_present_participants(self, now: datetime) -> int:
        now_utc = ensure_utc(now)
        today_vn = now_utc.astimezone(VN_TZ).date()
        day_start, _ = _day_bounds_utc(today_vn)
        stmt = select(func.count(MeetingParticipantModel.id)).where(
            MeetingParticipantModel.check_in_at.is_not(None),
            MeetingParticipantModel.check_in_at >= day_start,
            MeetingParticipantModel.attendance_status
            == AttendanceStatus.CHECKED_IN.value,
            or_(
                MeetingParticipantModel.check_out_at.is_(None),
                MeetingParticipantModel.check_out_at > now_utc,
            ),
        )
        return int((await self._session.scalar(stmt)) or 0)

    async def count_upcoming_participants(
        self, now: datetime, window_end: datetime
    ) -> int:
        stmt = (
            select(func.count(func.distinct(MeetingParticipantModel.user_id)))
            .join(MeetingModel, MeetingModel.id == MeetingParticipantModel.meeting_id)
            .where(
                MeetingModel.start_time >= ensure_utc(now),
                MeetingModel.start_time <= ensure_utc(window_end),
                MeetingParticipantModel.check_in_at.is_(None),
            )
        )
        return int((await self._session.scalar(stmt)) or 0)

    async def count_departing_participants(
        self, now: datetime, window_end: datetime
    ) -> int:
        stmt = (
            select(func.count(func.distinct(MeetingParticipantModel.user_id)))
            .join(MeetingModel, MeetingModel.id == MeetingParticipantModel.meeting_id)
            .where(
                MeetingParticipantModel.check_in_at.is_not(None),
                MeetingParticipantModel.check_out_at.is_(None),
                MeetingModel.end_time > ensure_utc(now),
                MeetingModel.end_time <= ensure_utc(window_end),
            )
        )
        return int((await self._session.scalar(stmt)) or 0)


__all__ = ["AsyncMeetingRepository"]
