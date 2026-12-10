from datetime import UTC, datetime

from loguru import logger

from app.homework.domain.value_objects import HomeworkOverdueDetected
from app.meeting.domain.events import (
    MeetingAbsenceDetected,
    ParticipantAbsenceRecorded,
    ParticipantLateRecorded,
)
from app.permission_request.domain.value_objects import RequestCategory
from app.permission_request.infrastructure.repository import PermissionRequestRepository
from app.shared.application.event_handler import EventHandler
from app.shared.domain.datetime_types import (
    DEFAULT_TIMEZONE,
    ensure_utc,
    format_user_time_with_offset,
)
from app.user.infrastructure.repository import UserRepository
from app.violation.application.create_violation_use_case import CreateViolationUseCase
from app.violation.infrastructure.repository import ViolationRepository


class AutomatedViolationHandler(EventHandler):
    """
    Xử lý các sự kiện vi phạm và quyết định kỷ luật tập trung.
    Lắng nghe sự kiện từ Meeting và Homework, tra cứu đơn xin phép và quyết định tạo vi phạm.
    """

    def __init__(
        self,
        create_violation_use_case: CreateViolationUseCase,
        permission_repo: PermissionRequestRepository,
        user_repo: UserRepository,
        violation_repo: ViolationRepository,
    ):
        self.create_violation_use_case = create_violation_use_case
        self.permission_repo = permission_repo
        self.user_repo = user_repo
        self.violation_repo = violation_repo

    async def handle(self, event):
        """Điều hướng sự kiện đến phương thức xử lý tương ứng."""
        if isinstance(event, (ParticipantAbsenceRecorded, MeetingAbsenceDetected)):
            await self._handle_meeting_absence(event)
        elif isinstance(event, ParticipantLateRecorded):
            await self._handle_meeting_late(event)
        elif isinstance(event, HomeworkOverdueDetected):
            await self._handle_homework_overdue(event)

    async def _handle_meeting_absence(
        self, event: ParticipantAbsenceRecorded | MeetingAbsenceDetected
    ):
        """Xử lý vắng họp: tra cứu đơn xin vắng và tạo vi phạm nếu không phép (idempotent)."""
        now = datetime.now(UTC)
        logger.info(
            f"🔍 [ViolationHandler] Processing absence for user {event.user_id} in meeting {event.meeting_id}"
        )

        requests = self.permission_repo.get_requests_for_meetings(
            [event.meeting_id], [event.user_id]
        )
        absence_req = next(
            (r for r in requests if r.category == RequestCategory.ABSENCE), None
        )

        if absence_req:
            logger.info(
                f"✅ [ViolationHandler] User {event.user_id} vắng có phép tại '{event.meeting_title}'"
            )
            return

        # Vắng không phép -> Kiểm tra idempotency trước khi tạo vi phạm
        reason = f"Vắng sinh hoạt: {event.meeting_title} (Không xin phép)"
        if self.violation_repo.exists_by_user_and_reason(event.user_id, reason):
            logger.info(
                f"⏭️ [ViolationHandler] Absence violation already exists for user {event.user_id}, skipping"
            )
            return

        occurrence_date = (
            ensure_utc(event.start_time)
            if isinstance(event, ParticipantAbsenceRecorded)
            and event.start_time is not None
            else now
        )
        await self.create_violation_use_case.execute(
            user_ids=[event.user_id],
            reason=reason,
            date=occurrence_date,
            is_system=True,
            system_user_id=None,
        )
        logger.info(
            f"🚨 [ViolationHandler] Created absence violation for user {event.user_id}"
        )

    async def _handle_meeting_late(self, event: ParticipantLateRecorded):
        """Xử lý đi trễ: tra cứu đơn xin trễ, đối soát thời gian và tạo vi phạm nếu trễ không phép."""
        logger.info(
            f"🔍 [ViolationHandler] Processing late arrival for user {event.user_id} in meeting {event.meeting_id}"
        )

        requests = self.permission_repo.get_requests_for_meetings(
            [event.meeting_id], [event.user_id]
        )
        late_req = next(
            (r for r in requests if r.category == RequestCategory.LATE), None
        )

        if late_req is None:
            reason = f"Đi trễ sinh hoạt: {event.meeting_title} (Không xin phép)"
            if self.violation_repo.exists_by_user_and_reason(event.user_id, reason):
                logger.info(
                    f"⏭️ [ViolationHandler] Unexcused late violation already exists for user {event.user_id}, skipping"
                )
                return

            occurrence_date = ensure_utc(event.check_in_at)
            await self.create_violation_use_case.execute(
                user_ids=[event.user_id],
                reason=reason,
                date=occurrence_date,
                is_system=True,
                system_user_id=None,
            )
            logger.info(
                f"🚨 [ViolationHandler] Created unexcused late violation for user {event.user_id}"
            )
            return

        # Có đơn xin đi trễ -> Kiểm tra thời gian
        is_within_limit = True
        if late_req.start_time:
            limit_time = ensure_utc(late_req.start_time)
            check_in_time = ensure_utc(event.check_in_at)
            if check_in_time > limit_time:
                is_within_limit = False

        if is_within_limit:
            logger.info(
                f"✅ [ViolationHandler] User {event.user_id} đi trễ có phép tại '{event.meeting_title}'"
            )
            return

        user = self.user_repo.get_by_id(event.user_id)
        user_tz = user.timezone if user and user.timezone else DEFAULT_TIMEZONE
        limit_str = (
            format_user_time_with_offset(late_req.start_time, user_tz)
            if late_req.start_time
            else "thời gian quy định"
        )
        reason = (
            f"Đi trễ hơn thời gian xin phép ({limit_str}): {event.meeting_title}"
        )
        if self.violation_repo.exists_by_user_and_reason(event.user_id, reason):
            logger.info(
                f"⏭️ [ViolationHandler] Exceeded late violation already exists for user {event.user_id}, skipping"
            )
            return

        occurrence_date = ensure_utc(event.check_in_at)
        await self.create_violation_use_case.execute(
            user_ids=[event.user_id],
            reason=reason,
            date=occurrence_date,
            is_system=True,
            system_user_id=None,
        )
        logger.info(
            f"🚨 [ViolationHandler] Created exceeded late violation for user {event.user_id}"
        )

    async def _handle_homework_overdue(self, event: HomeworkOverdueDetected):
        """Xử lý bài tập quá hạn và tạo vi phạm."""
        now = datetime.now(UTC)
        logger.info(
            f"🔍 [ViolationHandler] Processing overdue homework for user {event.user_id} in homework {event.homework_id}"
        )
        reason_msg = event.reason or f"Quá hạn nộp bài tập: {event.homework_title}"
        occurrence_date = (
            ensure_utc(event.deadline) if event.deadline is not None else now
        )
        await self.create_violation_use_case.execute(
            user_ids=[event.user_id],
            reason=reason_msg,
            date=occurrence_date,
            is_system=True,
            system_user_id=None,
        )
        logger.info(
            f"🚨 [ViolationHandler] Created homework violation for user {event.user_id}"
        )
