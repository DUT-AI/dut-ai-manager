from datetime import datetime, timedelta

from sqlalchemy import and_, asc, case, desc, extract, select
from sqlalchemy.orm import Session, joinedload

from app.meeting.domain.participant import MeetingParticipant as DomainParticipant
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    ParticipantRole,
    PunctualityStatus,
)
from app.meeting.infrastructure.model import Meeting as ORMMeeting
from app.meeting.infrastructure.model import MeetingParticipant as ORMParticipant
from app.shared.domain.datetime_types import ensure_utc
from app.shared.infrastructure.base_repository import BaseRepository


class ParticipantRepository(BaseRepository[ORMParticipant, DomainParticipant]):
    def __init__(self, session: Session):
        super().__init__(session, ORMParticipant)

    def _to_domain(self, orm: ORMParticipant) -> DomainParticipant:
        return orm.to_entity()

    def _build_check_in_window_stmt(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ):
        ci = ensure_utc(check_in_time)
        ongoing_expr = and_(
            ORMMeeting.start_time <= ci,
            ORMMeeting.end_time >= ci,
        )
        return (
            select(ORMParticipant)
            .join(ORMMeeting, ORMMeeting.id == ORMParticipant.meeting_id)
            .where(
                ORMParticipant.user_id == user_id,
                ORMMeeting.start_time <= ci + timedelta(minutes=early_window_minutes),
                ORMMeeting.end_time >= ci,
            )
            .options(
                joinedload(ORMParticipant.user),
                joinedload(ORMParticipant.meeting),
            )
            .order_by(case({ongoing_expr: 0}, else_=1), asc(ORMMeeting.start_time))
        )

    def find_check_in_participation(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ) -> DomainParticipant | None:
        """Find highest-priority meeting participation in [start_time - 30m, end_time]."""
        stmt = self._build_check_in_window_stmt(
            user_id=user_id,
            check_in_time=check_in_time,
            early_window_minutes=early_window_minutes,
        ).limit(1)
        orm = self.session.scalars(stmt).first()
        return self._to_domain(orm) if orm else None

    def find_all_check_in_participations(
        self,
        user_id: int,
        check_in_time: datetime,
        early_window_minutes: int = 30,
    ) -> list[DomainParticipant]:
        """Find all meeting participations valid for check-in at check_in_time."""
        stmt = self._build_check_in_window_stmt(
            user_id=user_id,
            check_in_time=check_in_time,
            early_window_minutes=early_window_minutes,
        )
        orms = self.session.scalars(stmt).all()
        return [self._to_domain(orm) for orm in orms]

    def find_participation_in_time_window(
        self,
        user_id: int,
        window_start: datetime,
        window_end: datetime,
        now: datetime,
    ) -> DomainParticipant | None:
        """Find priority participation intersecting [window_start, window_end] for check-out."""
        ongoing_expr = and_(
            ORMMeeting.start_time <= now,
            ORMMeeting.end_time >= now,
        )
        stmt = (
            select(ORMParticipant)
            .join(ORMMeeting, ORMMeeting.id == ORMParticipant.meeting_id)
            .where(
                ORMParticipant.user_id == user_id,
                ORMMeeting.start_time < window_end,
                ORMMeeting.end_time > window_start,
            )
            .options(
                joinedload(ORMParticipant.user),
                joinedload(ORMParticipant.meeting),
            )
            .order_by(case({ongoing_expr: 0}, else_=1), desc(ORMMeeting.start_time))
            .limit(1)
        )
        orm = self.session.scalars(stmt).first()
        return self._to_domain(orm) if orm else None

    def find_all_participations_in_time_window(
        self,
        user_id: int,
        window_start: datetime,
        window_end: datetime,
        now: datetime,
    ) -> list[DomainParticipant]:
        """Find all participations intersecting [window_start, window_end] (used by CheckOutUseCase)."""
        ongoing_expr = and_(
            ORMMeeting.start_time <= now,
            ORMMeeting.end_time >= now,
        )
        stmt = (
            select(ORMParticipant)
            .join(ORMMeeting, ORMMeeting.id == ORMParticipant.meeting_id)
            .where(
                ORMParticipant.user_id == user_id,
                ORMMeeting.start_time < window_end,
                ORMMeeting.end_time > window_start,
            )
            .options(
                joinedload(ORMParticipant.user),
                joinedload(ORMParticipant.meeting),
            )
            .order_by(case({ongoing_expr: 0}, else_=1), desc(ORMMeeting.start_time))
        )
        orms = self.session.scalars(stmt).all()
        return [self._to_domain(orm) for orm in orms]

    def get_by_meeting_and_user(
        self, meeting_id: int, user_id: int
    ) -> DomainParticipant | None:
        stmt = select(ORMParticipant).where(
            and_(
                ORMParticipant.user_id == user_id,
                ORMParticipant.meeting_id == meeting_id,
            )
        )
        orm = self.session.scalars(stmt).first()
        return self._to_domain(orm) if orm else None

    def _apply_domain_fields(
        self, orm: ORMParticipant, domain: DomainParticipant
    ) -> None:
        orm.role = (
            domain.role.value
            if isinstance(domain.role, ParticipantRole)
            else str(domain.role)
        )
        orm.attendance_status = domain.attendance_status
        orm.punctuality_status = domain.punctuality_status
        orm.check_in_method = domain.check_in_method
        orm.is_manual_override = domain.is_manual_override
        orm.check_in_at = domain.check_in_at
        orm.check_out_at = domain.check_out_at
        orm.link_image = domain.link_image
        orm.check_in_event_id = domain.check_in_event_id
        orm.check_out_event_id = domain.check_out_event_id

    def save(self, domain: DomainParticipant) -> DomainParticipant:
        if domain.id:
            orm = self.session.get(ORMParticipant, domain.id)
            if not orm:
                assert domain.meeting_id is not None
                orm = ORMParticipant(
                    id=domain.id,
                    meeting_id=domain.meeting_id,
                    user_id=domain.user_id,
                )
        else:
            assert domain.meeting_id is not None
            orm = ORMParticipant(
                meeting_id=domain.meeting_id,
                user_id=domain.user_id,
            )

        self._apply_domain_fields(orm, domain)

        self.session.add(orm)
        self.session.flush()
        domain.id = orm.id
        return domain

    def get_completed_since(self, since: datetime) -> list[DomainParticipant]:
        """Lấy participants đã check-out sau thời điểm since."""
        stmt = (
            select(ORMParticipant)
            .where(
                ORMParticipant.check_out_at.is_not(None),
                ORMParticipant.check_out_at >= since,
            )
            .options(joinedload(ORMParticipant.user))
        )
        orms = self.session.scalars(stmt).all()
        return [self._to_domain(orm) for orm in orms]

    def delete_by_meeting(self, meeting_id: int) -> bool:
        statement = select(ORMParticipant).where(
            ORMParticipant.meeting_id == meeting_id
        )
        orms = self.session.scalars(statement).all()
        for orm in orms:
            self.session.delete(orm)
        return True

    def remove_participant(self, meeting_id: int, user_id: int) -> bool:
        """Xóa trực tiếp (hard delete) bản ghi participant khỏi buổi họp."""
        stmt = select(ORMParticipant).where(
            ORMParticipant.meeting_id == meeting_id,
            ORMParticipant.user_id == user_id,
        )
        orm = self.session.scalars(stmt).first()
        if not orm:
            return False
        self.session.delete(orm)
        self.session.flush()
        return True

    def add_participant(self, domain: DomainParticipant) -> DomainParticipant:
        """Thêm mới hoặc cập nhật participant trong buổi họp."""
        assert domain.meeting_id is not None
        stmt = select(ORMParticipant).where(
            ORMParticipant.meeting_id == domain.meeting_id,
            ORMParticipant.user_id == domain.user_id,
        )
        orm = self.session.scalars(stmt).first()
        if not orm:
            orm = ORMParticipant(
                meeting_id=domain.meeting_id,
                user_id=domain.user_id,
            )
        self._apply_domain_fields(orm, domain)
        self.session.add(orm)
        self.session.flush()
        return self._to_domain(orm)

    def bulk_create(
        self, meeting_id: int, participants: list[DomainParticipant]
    ) -> list[DomainParticipant]:
        """Tạo danh sách participants ban đầu khi tạo meeting mới."""
        created_orms: list[ORMParticipant] = []
        for dp in participants:
            po = ORMParticipant(
                meeting_id=meeting_id,
                user_id=dp.user_id,
            )
            self._apply_domain_fields(po, dp)
            self.session.add(po)
            created_orms.append(po)
        self.session.flush()
        return [self._to_domain(po) for po in created_orms]

    def sync_meeting_participants(
        self,
        meeting_id: int,
        new_trainers: set[int],
        new_trainees: set[int],
    ) -> None:
        """Đồng bộ danh sách Trainer và Trainee của meeting theo set user_id."""
        stmt = select(ORMParticipant).where(
            ORMParticipant.meeting_id == meeting_id,
        )
        existing_participants = self.session.scalars(stmt).all()
        existing_map = {p.user_id: p for p in existing_participants}

        all_target_user_ids = new_trainers | new_trainees

        # 1. Hard delete các participant không còn trong danh sách mới
        for old_user_id, old_p in existing_map.items():
            if old_user_id not in all_target_user_ids:
                self.session.delete(old_p)

        # 2. Cập nhật hoặc thêm mới Trainer
        for uid in new_trainers:
            if uid in existing_map:
                existing = existing_map[uid]
                existing.role = ParticipantRole.TRAINER.value
                self.session.add(existing)
            else:
                po = ORMParticipant(
                    meeting_id=meeting_id,
                    user_id=uid,
                    role=ParticipantRole.TRAINER.value,
                    attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                    punctuality_status=PunctualityStatus.PENDING,
                    is_manual_override=False,
                )
                self.session.add(po)

        # 3. Cập nhật hoặc thêm mới Trainee
        for uid in new_trainees:
            if uid in existing_map:
                existing = existing_map[uid]
                existing.role = ParticipantRole.TRAINEE.value
                self.session.add(existing)
            else:
                po = ORMParticipant(
                    meeting_id=meeting_id,
                    user_id=uid,
                    role=ParticipantRole.TRAINEE.value,
                    attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                    punctuality_status=PunctualityStatus.PENDING,
                    is_manual_override=False,
                )
                self.session.add(po)

        self.session.flush()

    def get_by_user_and_month(
        self, user_id: int, month: int, year: int
    ) -> list[DomainParticipant]:
        """Lấy tất cả session đã check-in của user trong tháng."""
        stmt = (
            select(ORMParticipant)
            .join(ORMMeeting, ORMParticipant.meeting_id == ORMMeeting.id)
            .where(
                ORMParticipant.user_id == user_id,
                ORMParticipant.check_in_at.is_not(None),
                extract("month", ORMMeeting.start_time) == month,
                extract("year", ORMMeeting.start_time) == year,
            )
            .order_by(ORMMeeting.start_time.asc())
            .options(joinedload(ORMParticipant.user))
        )
        return [self._to_domain(orm) for orm in self.session.scalars(stmt).all()]

    def get_all_by_month(self, month: int, year: int) -> list[DomainParticipant]:
        """Lấy tất cả session đã check-in của user trong tháng."""
        stmt = (
            select(ORMParticipant)
            .join(ORMMeeting, ORMParticipant.meeting_id == ORMMeeting.id)
            .where(
                ORMParticipant.check_in_at.is_not(None),
                extract("month", ORMMeeting.start_time) == month,
                extract("year", ORMMeeting.start_time) == year,
            )
            .order_by(ORMMeeting.start_time.asc())
            .options(joinedload(ORMParticipant.user))
        )
        return [self._to_domain(orm) for orm in self.session.scalars(stmt).all()]


__all__ = ["ParticipantRepository"]
