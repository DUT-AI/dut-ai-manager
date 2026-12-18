"""Async repository for ``MeetingParticipant`` queries and persistence (T004)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import and_, asc, case, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.meeting.application.ports import ParticipantRepositoryPort
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.infrastructure.model import MeetingModel, MeetingParticipantModel
from app.shared.domain.datetime_types import ensure_utc


class AsyncParticipantRepository(ParticipantRepositoryPort):
    """Async SQLAlchemy adapter for the participant entity."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _build_check_in_window_stmt(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ):
        ci = ensure_utc(check_in_time)
        ongoing_expr = and_(
            MeetingModel.start_time <= ci,
            MeetingModel.end_time >= ci,
        )
        return (
            select(MeetingParticipantModel)
            .join(MeetingModel, MeetingModel.id == MeetingParticipantModel.meeting_id)
            .where(
                MeetingParticipantModel.user_id == user_id,
                MeetingModel.start_time
                <= ci + timedelta(minutes=early_window_minutes),
                MeetingModel.end_time >= ci,
            )
            .order_by(case((ongoing_expr, 0), else_=1), asc(MeetingModel.start_time))
        )

    async def find_check_in_participation(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ) -> MeetingParticipant | None:
        stmt = self._build_check_in_window_stmt(
            user_id=user_id,
            check_in_time=check_in_time,
            early_window_minutes=early_window_minutes,
        ).limit(1)
        model = (await self._session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def find_all_check_in_participations(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ) -> list[MeetingParticipant]:
        stmt = self._build_check_in_window_stmt(
            user_id=user_id,
            check_in_time=check_in_time,
            early_window_minutes=early_window_minutes,
        )
        models = (await self._session.scalars(stmt)).all()
        return [model.to_entity() for model in models]

    def _time_window_stmt(
        self,
        user_id: int,
        window_start: datetime,
        window_end: datetime,
        now: datetime,
    ):
        now_utc = ensure_utc(now)
        ongoing_expr = and_(
            MeetingModel.start_time <= now_utc,
            MeetingModel.end_time >= now_utc,
        )
        return (
            select(MeetingParticipantModel)
            .join(MeetingModel, MeetingModel.id == MeetingParticipantModel.meeting_id)
            .where(
                MeetingParticipantModel.user_id == user_id,
                MeetingModel.start_time < ensure_utc(window_end),
                MeetingModel.end_time > ensure_utc(window_start),
            )
            .order_by(case((ongoing_expr, 0), else_=1), desc(MeetingModel.start_time))
        )

    async def find_all_participations_in_time_window(
        self,
        user_id: int,
        window_start: datetime,
        window_end: datetime,
        now: datetime,
    ) -> list[MeetingParticipant]:
        stmt = self._time_window_stmt(user_id, window_start, window_end, now)
        models = (await self._session.scalars(stmt)).all()
        return [model.to_entity() for model in models]

    async def get_by_meeting_and_user(
        self, meeting_id: int, user_id: int
    ) -> MeetingParticipant | None:
        stmt = select(MeetingParticipantModel).where(
            MeetingParticipantModel.meeting_id == meeting_id,
            MeetingParticipantModel.user_id == user_id,
        )
        model = (await self._session.scalars(stmt)).first()
        return model.to_entity() if model is not None else None

    async def save(self, participant: MeetingParticipant) -> MeetingParticipant:
        if participant.id is not None:
            model = await self._session.get(MeetingParticipantModel, participant.id)
        else:
            model = None

        if model is None:
            model = MeetingParticipantModel.from_entity(participant)
            if participant.meeting_id is not None:
                model.meeting_id = participant.meeting_id
            self._session.add(model)
        else:
            model.user_id = participant.user_id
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

        await self._session.flush()
        participant.id = model.id
        return model.to_entity()


__all__ = ["AsyncParticipantRepository"]
