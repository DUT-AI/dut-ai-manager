"""Unit tests for the modern meeting CQRS handlers and async repositories.

Handlers are re-exported from ``app.meeting.application`` and always run against
the shared ``FakeAsyncUnitOfWork``. Outbox domain events are asserted through the
unit of work instead of an event bus. LATE/ABSENT permission reconciliation now
lives in the permission_request/violation outbox handlers, so these tests drive
the aggregate-owned ``has_excused_absence`` / ``excused_late_until`` flags.
"""

from datetime import UTC, date, datetime, timedelta
from unittest.mock import ANY, AsyncMock, MagicMock

import pytest

from app.meeting.application import (
    BatchCheckInCommandHandler,
    CheckInCommandHandler,
    CheckInWithCardCommandHandler,
    CheckMeetingAttendanceCommandHandler,
    CheckOutCommandHandler,
    CreateMeetingCommandHandler,
    UpdateMeetingCommandHandler,
    UpdateParticipantStatusCommandHandler,
)
from app.meeting.contracts import (
    MeetingCreatedEvent,
    ParticipantCheckedInEvent,
    ParticipantUnexcusedAbsenceDetectedEvent,
    ParticipantUnexcusedLateDetectedEvent,
)
from app.meeting.domain.constants import MEETING_ATTENDANCE_CHECK_DELAY_DAYS
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.meeting.infrastructure.model import MeetingParticipantModel
from app.meeting.infrastructure.repositories.participant_repository import (
    AsyncParticipantRepository,
)
from app.meeting.schemas import (
    MeetingCreate,
    MeetingUpdate,
    UpdateParticipantStatusRequest,
)
from app.shared.domain.datetime_types import VN_TZ
from app.shared.domain.exceptions import ValidationDomainError
from app.user.contracts import UserSummaryDto


@pytest.mark.asyncio
async def test_check_meeting_attendance_finalizes_roster_and_records_outbox_events(
    fake_uow,
):
    """End-of-day job: finalize roster, count published events, record outbox events."""
    start_time = datetime(2026, 9, 10, 11, 0, tzinfo=UTC)
    end_time = datetime(2026, 9, 10, 14, 0, tzinfo=UTC)

    p_no_checkin = MeetingParticipant(id=1, user_id=101)
    p_ontime = MeetingParticipant(
        id=2,
        user_id=102,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.CARD,
        check_in_at=start_time + timedelta(minutes=2),
    )
    p_late = MeetingParticipant(
        id=3,
        user_id=103,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_UNEXCUSED,
        check_in_method=CheckInMethod.FACE,
        check_in_at=start_time + timedelta(minutes=20),
    )
    p_late_excused = MeetingParticipant(
        id=4,
        user_id=104,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_EXCUSED,
        check_in_method=CheckInMethod.CARD,
        check_in_at=start_time + timedelta(minutes=15),
        excused_late_until=start_time + timedelta(minutes=20),
    )
    p_manual_absent_excused = MeetingParticipant(
        id=5,
        user_id=105,
        attendance_status=AttendanceStatus.ABSENT,
        punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
        is_manual_override=True,
    )
    p_manual_checked_in = MeetingParticipant(
        id=6,
        user_id=106,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.ADMIN,
        check_in_at=start_time + timedelta(minutes=30),
        is_manual_override=True,
    )

    dummy_meeting = Meeting(
        id=10,
        title="Sinh hoạt định kỳ 10/9",
        start_time=start_time,
        end_time=end_time,
        require_check_in=True,
        participants=[
            p_no_checkin,
            p_ontime,
            p_late,
            p_late_excused,
            p_manual_absent_excused,
            p_manual_checked_in,
        ],
    )

    meeting_repo = AsyncMock()
    meeting_repo.list_by_date.return_value = [dummy_meeting]
    meeting_repo.get_by_id.return_value = dummy_meeting

    handler = CheckMeetingAttendanceCommandHandler(
        meeting_repo=meeting_repo,
        uow=fake_uow,
    )

    events_count = await handler.execute(target_date=date(2026, 9, 10))

    assert events_count == 2
    meeting_repo.get_by_id.assert_awaited_once_with(10, for_update=True)
    meeting_repo.save.assert_awaited_once_with(dummy_meeting)
    assert fake_uow.commits == 1

    absence_events = fake_uow.events_of(ParticipantUnexcusedAbsenceDetectedEvent)
    late_events = fake_uow.events_of(ParticipantUnexcusedLateDetectedEvent)
    assert [e.user_id for e in absence_events] == [101]
    assert [e.user_id for e in late_events] == [103]
    assert late_events[0].late_minutes == 20

    assert p_no_checkin.attendance_status == AttendanceStatus.ABSENT
    assert p_no_checkin.punctuality_status == PunctualityStatus.ABSENT_UNEXCUSED
    assert p_ontime.attendance_status == AttendanceStatus.CHECKED_OUT
    assert p_ontime.punctuality_status == PunctualityStatus.ON_TIME
    assert p_ontime.check_out_at == end_time
    assert p_late.attendance_status == AttendanceStatus.CHECKED_OUT
    assert p_late.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
    assert p_late_excused.attendance_status == AttendanceStatus.CHECKED_OUT
    assert p_late_excused.punctuality_status == PunctualityStatus.LATE_EXCUSED
    assert (
        p_manual_absent_excused.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    )
    assert p_manual_checked_in.attendance_status == AttendanceStatus.CHECKED_IN
    assert p_manual_checked_in.punctuality_status == PunctualityStatus.ON_TIME


@pytest.mark.asyncio
async def test_check_meeting_attendance_default_target_date_uses_delay_constant(
    fake_uow,
):
    """target_date=None -> quét (today theo VN_TZ - MEETING_ATTENDANCE_CHECK_DELAY_DAYS)."""
    meeting_repo = AsyncMock()
    meeting_repo.list_by_date.return_value = []

    handler = CheckMeetingAttendanceCommandHandler(
        meeting_repo=meeting_repo,
        uow=fake_uow,
    )

    now_vn = datetime.now(UTC).astimezone(VN_TZ)
    expected_target_date = now_vn.date() - timedelta(
        days=MEETING_ATTENDANCE_CHECK_DELAY_DAYS
    )

    result = await handler.execute()

    assert result == 0
    meeting_repo.list_by_date.assert_awaited_once_with(expected_target_date)
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_check_meeting_attendance_skips_upcoming_and_ongoing_meetings(
    fake_uow,
):
    """Không được chốt vắng hay phát vi phạm cho buổi họp chưa bắt đầu hoặc đang diễn ra."""
    now = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)  # 17:00 VN
    p_upcoming = MeetingParticipant(id=1, user_id=201)
    p_ongoing = MeetingParticipant(id=2, user_id=202)
    p_finished = MeetingParticipant(id=3, user_id=203)

    upcoming_meeting = Meeting(
        id=21,
        title="Buổi họp tối nay (chưa bắt đầu)",
        start_time=datetime(2026, 12, 22, 11, 0, tzinfo=UTC),
        end_time=datetime(2026, 12, 22, 13, 0, tzinfo=UTC),
        require_check_in=True,
        participants=[p_upcoming],
    )
    ongoing_meeting = Meeting(
        id=22,
        title="Buổi họp đang diễn ra",
        start_time=datetime(2026, 12, 22, 9, 0, tzinfo=UTC),
        end_time=datetime(2026, 12, 22, 11, 0, tzinfo=UTC),
        require_check_in=True,
        participants=[p_ongoing],
    )
    finished_meeting = Meeting(
        id=23,
        title="Buổi họp sáng nay (đã kết thúc)",
        start_time=datetime(2026, 12, 22, 1, 0, tzinfo=UTC),
        end_time=datetime(2026, 12, 22, 3, 0, tzinfo=UTC),
        require_check_in=True,
        participants=[p_finished],
    )

    meeting_repo = AsyncMock()
    meeting_repo.list_by_date.return_value = [
        upcoming_meeting,
        ongoing_meeting,
        finished_meeting,
    ]
    meeting_repo.get_by_id.return_value = finished_meeting

    handler = CheckMeetingAttendanceCommandHandler(
        meeting_repo=meeting_repo,
        uow=fake_uow,
    )

    events_count = await handler.execute(target_date=date(2026, 12, 22), now=now)

    assert events_count == 1
    meeting_repo.get_by_id.assert_awaited_once_with(23, for_update=True)
    assert fake_uow.commits == 1

    # Buổi chưa bắt đầu & đang diễn ra phải giữ nguyên NOT_CHECKED_IN / PENDING
    assert p_upcoming.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert p_upcoming.punctuality_status == PunctualityStatus.PENDING
    assert p_ongoing.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert p_ongoing.punctuality_status == PunctualityStatus.PENDING

    # Chỉ buổi đã kết thúc mới bị chốt vắng và phát sự kiện vi phạm
    assert p_finished.attendance_status == AttendanceStatus.ABSENT
    assert p_finished.punctuality_status == PunctualityStatus.ABSENT_UNEXCUSED
    absence_events = fake_uow.events_of(ParticipantUnexcusedAbsenceDetectedEvent)
    assert [e.user_id for e in absence_events] == [203]


@pytest.mark.asyncio
async def test_update_meeting_preserves_participant_attendance_status(fake_uow):
    """UpdateMeetingCommandHandler không reset điểm danh của participant cũ khi đổi roster."""
    check_in_dt = datetime(2026, 9, 10, 11, 5, tzinfo=UTC)
    existing_p = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.FACE,
        check_in_at=check_in_dt,
        link_image="https://example.com/face.jpg",
    )
    domain_meeting = Meeting(
        id=10,
        title="Old Title",
        start_time=datetime(2026, 9, 10, 11, 0, tzinfo=UTC),
        end_time=datetime(2026, 9, 10, 13, 0, tzinfo=UTC),
        participants=[existing_p],
    )

    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = domain_meeting
    user_query = AsyncMock()
    user_query.get_summaries_by_ids.return_value = {}

    handler = UpdateMeetingCommandHandler(
        repository=meeting_repo,
        uow=fake_uow,
        user_query=user_query,
    )

    result = await handler.execute(
        meeting_id=10,
        data=MeetingUpdate(
            title="New Title",
            trainer_ids=[101],
            trainee_ids=[102],
        ),
    )

    meeting_repo.get_by_id.assert_awaited_once_with(10, for_update=True)
    meeting_repo.save.assert_awaited_once_with(domain_meeting)
    assert fake_uow.commits == 1

    # Participant cũ giữ nguyên điểm danh, chỉ đổi vai trò
    assert existing_p.role == ParticipantRole.TRAINER
    assert existing_p.attendance_status == AttendanceStatus.CHECKED_IN
    assert existing_p.punctuality_status == PunctualityStatus.ON_TIME
    assert existing_p.check_in_method == CheckInMethod.FACE

    # Participant mới vào roster ở trạng thái chờ
    new_p = domain_meeting.participant_for(102)
    assert new_p is not None
    assert new_p.role == ParticipantRole.TRAINEE
    assert new_p.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert new_p.punctuality_status == PunctualityStatus.PENDING

    assert result.title == "New Title"
    assert [t.id for t in result.trainers] == [101]


@pytest.mark.asyncio
async def test_update_meeting_without_user_ids_preserves_participants(fake_uow):
    """UpdateMeetingCommandHandler không làm mất participants khi không truyền user_ids."""
    existing_p = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.ADMIN,
        check_in_at=datetime(2026, 9, 10, 11, 5, tzinfo=UTC),
    )
    domain_meeting = Meeting(
        id=10,
        title="Old Title",
        start_time=datetime(2026, 9, 10, 11, 0, tzinfo=UTC),
        end_time=datetime(2026, 9, 10, 13, 0, tzinfo=UTC),
        participants=[existing_p],
    )

    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = domain_meeting
    user_query = AsyncMock()
    user_query.get_summaries_by_ids.return_value = {}

    handler = UpdateMeetingCommandHandler(
        repository=meeting_repo,
        uow=fake_uow,
        user_query=user_query,
    )

    result = await handler.execute(
        meeting_id=10,
        data=MeetingUpdate(title="Updated Title Only"),
    )

    assert result.title == "Updated Title Only"
    assert len(domain_meeting.participants) == 1
    assert domain_meeting.participants[0].attendance_status == (
        AttendanceStatus.CHECKED_IN
    )
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_participant_repository_save_persists_all_fields():
    """AsyncParticipantRepository.save cập nhật đầy đủ các trường attendance vào ORM model."""
    session = AsyncMock()
    orm_p = MeetingParticipantModel(id=1, meeting_id=10, user_id=101)
    session.get.return_value = orm_p

    repo = AsyncParticipantRepository(session=session)

    check_in_dt = datetime(2026, 10, 30, 12, 10, tzinfo=UTC)
    check_out_dt = datetime(2026, 10, 30, 14, 0, tzinfo=UTC)
    domain_p = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        attendance_status=AttendanceStatus.CHECKED_OUT,
        punctuality_status=PunctualityStatus.LATE_UNEXCUSED,
        check_in_method=CheckInMethod.FACE,
        is_manual_override=True,
        check_in_at=check_in_dt,
        check_out_at=check_out_dt,
        link_image="https://minio/proof.jpg",
        check_in_event_id="evt_in_123",
        check_out_event_id="evt_out_456",
        has_excused_absence=True,
        excused_late_until=check_in_dt,
    )

    saved = await repo.save(domain_p)

    assert saved.id == 1
    assert orm_p.attendance_status == AttendanceStatus.CHECKED_OUT.value
    assert orm_p.punctuality_status == PunctualityStatus.LATE_UNEXCUSED.value
    assert orm_p.check_in_method == CheckInMethod.FACE.value
    assert orm_p.is_manual_override is True
    assert orm_p.check_in_at == check_in_dt
    assert orm_p.check_out_at == check_out_dt
    assert orm_p.link_image == "https://minio/proof.jpg"
    assert orm_p.check_in_event_id == "evt_in_123"
    assert orm_p.check_out_event_id == "evt_out_456"
    assert orm_p.has_excused_absence is True
    assert orm_p.excused_late_until == check_in_dt

    session.add.assert_not_called()
    session.flush.assert_awaited_once()

    # Trả về entity domain đã map lại từ ORM
    assert saved.attendance_status == AttendanceStatus.CHECKED_OUT
    assert saved.check_in_event_id == "evt_in_123"
    assert saved.has_excused_absence is True


@pytest.mark.asyncio
async def test_checkin_command_face_late_excused_and_idempotency(fake_uow):
    """CheckInCommandHandler: FACE method, excused_late_until -> LATE_EXCUSED, idempotency."""
    meeting_repo = AsyncMock()
    participant_repo = AsyncMock()
    minio_service = MagicMock()
    minio_service.upload_file = AsyncMock(return_value="https://minio/bulk_face.jpg")
    user_query = AsyncMock()
    user_query.get_summaries_by_ids.return_value = {}
    sse_broker = MagicMock()
    sse_broker.broadcast_event = AsyncMock()

    meeting_start = datetime(2026, 10, 30, 12, 0, tzinfo=UTC)
    meeting_end = datetime(2026, 10, 30, 14, 0, tzinfo=UTC)
    check_in_time = datetime(2026, 10, 30, 12, 18, tzinfo=UTC)

    participant = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        excused_late_until=datetime(2026, 10, 30, 12, 20, tzinfo=UTC),
    )
    dummy_meeting = Meeting(
        id=10,
        title="Buổi sinh hoạt DDD",
        start_time=meeting_start,
        end_time=meeting_end,
        participants=[participant],
    )
    meeting_repo.get_by_id.return_value = dummy_meeting
    participant_repo.find_all_check_in_participations.return_value = [participant]

    handler = CheckInCommandHandler(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        uow=fake_uow,
        minio_service=minio_service,
        user_query=user_query,
        sse_broker=sse_broker,
    )

    mock_image = MagicMock()
    mock_image.read = AsyncMock(return_value=b"fake-image-bytes")
    mock_image.filename = "cam.jpg"
    mock_image.content_type = "image/jpeg"

    responses, message = await handler.execute(
        user_ids=[101],
        image=mock_image,
        client_time="2026-10-30T12:18:00Z",
        client_event_id="evt_bulk_99",
    )

    assert len(responses) == 1
    assert "Buổi sinh hoạt DDD" in message
    p = participant
    assert p.attendance_status == AttendanceStatus.CHECKED_IN
    assert p.punctuality_status == PunctualityStatus.LATE_EXCUSED
    assert p.check_in_method == CheckInMethod.FACE
    assert p.check_in_at == check_in_time
    assert p.link_image == "https://minio/bulk_face.jpg"
    assert p.check_in_event_id == "evt_bulk_99"

    meeting_repo.save.assert_awaited_once_with(dummy_meeting)
    assert fake_uow.commits == 1
    sse_broker.broadcast_event.assert_awaited_once()
    checked_events = fake_uow.events_of(ParticipantCheckedInEvent)
    assert len(checked_events) == 1
    assert checked_events[0].punctuality_status == PunctualityStatus.LATE_EXCUSED.value

    # Retry with same client_event_id -> idempotent, no extra save/commit/publish
    responses_retry, message_retry = await handler.execute(
        user_ids=[101],
        image=mock_image,
        client_time="2026-10-30T12:25:00Z",
        client_event_id="evt_bulk_99",
    )
    assert responses_retry == []
    assert "trùng lặp" in message_retry
    assert meeting_repo.save.await_count == 1
    assert fake_uow.commits == 1
    assert sse_broker.broadcast_event.await_count == 1


@pytest.mark.asyncio
async def test_checkin_with_card_command_late_excused_and_duplicate_guard(fake_uow):
    """CheckInWithCardCommandHandler: CARD + excused window -> LATE_EXCUSED, chặn quẹt lặp."""
    meeting_repo = AsyncMock()
    participant_repo = AsyncMock()
    user_query = AsyncMock()
    user_query.get_summary_by_card_code.return_value = UserSummaryDto(
        id=101,
        name="Nguyen Van A",
        email="a@dut.udn.vn",
        avatar_url=None,
        timezone="Asia/Ho_Chi_Minh",
        is_active=True,
    )
    tts_service = MagicMock()
    tts_service.synthesize_with_cache = AsyncMock(return_value=b"RIFF_FAKE_AUDIO_BYTES")
    minio_service = MagicMock()
    sse_broker = MagicMock()
    sse_broker.broadcast_event = AsyncMock()

    now = datetime.now(UTC)
    meeting_start = now - timedelta(minutes=15)
    meeting_end = now + timedelta(minutes=90)

    participant = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        excused_late_until=now + timedelta(minutes=10),
    )
    dummy_meeting = Meeting(
        id=10,
        title="Buổi sinh hoạt Card",
        start_time=meeting_start,
        end_time=meeting_end,
        participants=[participant],
    )
    meeting_repo.get_by_id.return_value = dummy_meeting
    participant_repo.find_check_in_participation.return_value = participant

    handler = CheckInWithCardCommandHandler(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        uow=fake_uow,
        user_query=user_query,
        tts_service=tts_service,
        minio_service=minio_service,
        sse_broker=sse_broker,
    )

    msg, audio = await handler.execute(card_code="CARD_123456")

    assert "thành công" in msg
    assert audio == b"RIFF_FAKE_AUDIO_BYTES"
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.LATE_EXCUSED
    assert participant.check_in_method == CheckInMethod.CARD
    assert participant.check_in_at is not None

    meeting_repo.save.assert_awaited_once_with(dummy_meeting)
    assert fake_uow.commits == 1
    sse_broker.broadcast_event.assert_awaited_once()

    # Second card tap while already CHECKED_IN -> duplicate message, no save/commit
    msg_dup, _ = await handler.execute(card_code="CARD_123456")
    assert "đã điểm danh" in msg_dup
    assert meeting_repo.save.await_count == 1
    assert fake_uow.commits == 1
    assert sse_broker.broadcast_event.await_count == 1


@pytest.mark.asyncio
async def test_checkout_command_offline_window_and_preserves_punctuality(fake_uow):
    """CheckOutCommandHandler: cửa sổ ±30 phút, tách check_out_event_id, giữ LATE_UNEXCUSED."""
    meeting_repo = AsyncMock()
    participant_repo = AsyncMock()
    user_query = AsyncMock()
    user_query.get_summary.return_value = None
    sse_broker = MagicMock()
    sse_broker.broadcast_event = AsyncMock()

    offline_ci = datetime(2026, 10, 30, 12, 15, tzinfo=UTC)
    offline_co = datetime(2026, 10, 30, 13, 55, tzinfo=UTC)
    participant = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_UNEXCUSED,
        check_in_method=CheckInMethod.FACE,
        check_in_at=offline_ci,
        check_in_event_id="evt_ci_1",
    )
    meeting = Meeting(
        id=10,
        title="Offline Sync Meeting",
        start_time=datetime(2026, 10, 30, 12, 0, tzinfo=UTC),
        end_time=datetime(2026, 10, 30, 14, 0, tzinfo=UTC),
        participants=[participant],
    )
    meeting_repo.get_by_id.return_value = meeting
    participant_repo.find_all_participations_in_time_window.return_value = [participant]

    handler = CheckOutCommandHandler(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        uow=fake_uow,
        user_query=user_query,
        sse_broker=sse_broker,
    )

    updated = await handler.execute(
        user_id=101,
        client_time="2026-10-30T13:55:00Z",
        client_event_id="evt_co_1",
    )

    participant_repo.find_all_participations_in_time_window.assert_awaited_once_with(
        101,
        offline_co - timedelta(minutes=30),
        offline_co + timedelta(minutes=30),
        ANY,
    )
    assert len(updated) == 1
    assert participant.attendance_status == AttendanceStatus.CHECKED_OUT
    assert participant.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
    assert participant.check_in_method == CheckInMethod.FACE
    assert participant.check_in_event_id == "evt_ci_1"
    assert participant.check_out_event_id == "evt_co_1"
    assert participant.check_out_at == offline_co
    assert updated[0].attendance_status == AttendanceStatus.CHECKED_OUT

    meeting_repo.save.assert_awaited_once_with(meeting)
    assert fake_uow.commits == 1
    sse_broker.broadcast_event.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_participant_status_manual_override_and_reset(fake_uow):
    """UpdateParticipantStatusCommandHandler: ma trận hợp lệ, ADMIN override, từ chối tổ hợp sai, reset."""
    meeting_start = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
    meeting_end = datetime(2026, 11, 1, 14, 0, tzinfo=UTC)
    participant = MeetingParticipant(
        id=1, meeting_id=833, user_id=10, has_excused_absence=True
    )
    dummy_meeting = Meeting(
        id=833,
        title="Manual Override Meeting",
        start_time=meeting_start,
        end_time=meeting_end,
        participants=[participant],
    )

    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = dummy_meeting
    participant_repo = AsyncMock()
    participant_repo.save.return_value = participant
    user_query = AsyncMock()
    user_query.get_summary.return_value = None

    handler = UpdateParticipantStatusCommandHandler(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        uow=fake_uow,
        user_query=user_query,
    )

    # 1. Mark present -> ADMIN + is_manual_override=True + default start_time
    res = await handler.execute(
        meeting_id=833,
        user_id=10,
        data=UpdateParticipantStatusRequest(
            attendance_status=AttendanceStatus.CHECKED_IN,
            punctuality_status=PunctualityStatus.ON_TIME,
        ),
    )
    assert res.attendance_status == AttendanceStatus.CHECKED_IN
    assert res.punctuality_status == PunctualityStatus.ON_TIME
    assert res.check_in_method == CheckInMethod.ADMIN
    assert res.is_manual_override is True
    assert res.check_in_at == meeting_start

    # 2. Invalid combination -> ValidationDomainError (HTTP 400)
    with pytest.raises(ValidationDomainError, match="Tổ hợp trạng thái không hợp lệ"):
        await handler.execute(
            meeting_id=833,
            user_id=10,
            data=UpdateParticipantStatusRequest(
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
            ),
        )
    assert fake_uow.commits == 1

    # 3. Reset NOT_CHECKED_IN + PENDING với has_excused_absence -> ABSENT_EXCUSED
    res_reset = await handler.execute(
        meeting_id=833,
        user_id=10,
        data=UpdateParticipantStatusRequest(
            attendance_status=AttendanceStatus.NOT_CHECKED_IN,
            punctuality_status=PunctualityStatus.PENDING,
        ),
    )
    assert res_reset.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert res_reset.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    assert res_reset.check_in_at is None
    assert res_reset.check_in_method is None
    assert res_reset.is_manual_override is False
    assert fake_uow.commits == 2


@pytest.mark.asyncio
async def test_batch_check_in_command_admin_override_skips_excused(fake_uow):
    """BatchCheckInCommandHandler: ADMIN + is_manual_override=True, bỏ qua ABSENT_EXCUSED."""
    meeting_start = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)
    meeting_end = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)

    p_pending = MeetingParticipant(id=1, meeting_id=20, user_id=101)
    p_absent_excused = MeetingParticipant(
        id=2,
        meeting_id=20,
        user_id=102,
        attendance_status=AttendanceStatus.NOT_CHECKED_IN,
        punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
    )
    p_already_in = MeetingParticipant(
        id=3,
        meeting_id=20,
        user_id=103,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.CARD,
        check_in_at=meeting_start,
    )
    dummy_meeting = Meeting(
        id=20,
        title="Batch Check-in Meeting",
        start_time=meeting_start,
        end_time=meeting_end,
        participants=[p_pending, p_absent_excused, p_already_in],
    )

    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = dummy_meeting
    user_query = AsyncMock()
    user_query.get_summaries_by_ids.return_value = {}

    handler = BatchCheckInCommandHandler(
        meeting_repo=meeting_repo,
        uow=fake_uow,
        user_query=user_query,
    )

    updated = await handler.execute(meeting_id=20, user_ids=None)

    assert len(updated) == 1
    assert updated[0].user_id == 101
    assert p_pending.attendance_status == AttendanceStatus.CHECKED_IN
    assert p_pending.punctuality_status == PunctualityStatus.ON_TIME
    assert p_pending.check_in_method == CheckInMethod.ADMIN
    assert p_pending.is_manual_override is True
    assert p_pending.check_in_at == meeting_start
    assert p_absent_excused.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert p_absent_excused.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    assert p_already_in.check_in_method == CheckInMethod.CARD

    meeting_repo.save.assert_awaited_once_with(dummy_meeting)
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_create_meeting_command_assigns_roles_and_records_created_event(
    fake_uow,
):
    """CreateMeetingCommandHandler: Trainer wins duplicates, MeetingCreatedEvent qua outbox."""
    created_meetings: list[Meeting] = []

    def _stamp_id(meeting: Meeting) -> Meeting:
        meeting.id = 105
        created_meetings.append(meeting)
        return meeting

    meeting_repo = AsyncMock()
    meeting_repo.count_concurrent_participants.return_value = 5
    meeting_repo.add.side_effect = _stamp_id
    user_query = AsyncMock()
    user_query.get_summaries_by_ids.return_value = {}

    handler = CreateMeetingCommandHandler(
        repository=meeting_repo,
        uow=fake_uow,
        user_query=user_query,
    )

    meeting_start = datetime(2026, 11, 5, 12, 0, tzinfo=UTC)
    meeting_end = datetime(2026, 11, 5, 14, 0, tzinfo=UTC)

    result = await handler.execute(
        data=MeetingCreate(
            title="Buổi học AI & ML",
            start_time=meeting_start,
            end_time=meeting_end,
            trainer_ids=[10, 11],
            trainee_ids=[11, 21, 22],
        ),
        creator_id=1,
    )

    assert result.id == 105
    assert result.created_by == 1
    assert sorted(t.id for t in result.trainers) == [10, 11]

    meeting = created_meetings[0]
    assert len(meeting.participants) == 4
    assert {p.user_id for p in meeting.trainers} == {10, 11}
    assert {p.user_id for p in meeting.trainees} == {21, 22}

    created_events = fake_uow.events_of(MeetingCreatedEvent)
    assert len(created_events) == 1
    assert created_events[0].participant_ids == (10, 11, 21, 22)
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_create_meeting_command_allows_no_trainer(fake_uow):
    """CreateMeetingCommandHandler cho phép tạo meeting không có Trainer (buổi tự học nhóm)."""
    created_meetings: list[Meeting] = []

    def _stamp_id(meeting: Meeting) -> Meeting:
        meeting.id = 106
        created_meetings.append(meeting)
        return meeting

    meeting_repo = AsyncMock()
    meeting_repo.count_concurrent_participants.return_value = 0
    meeting_repo.add.side_effect = _stamp_id
    user_query = AsyncMock()
    user_query.get_summaries_by_ids.return_value = {}

    handler = CreateMeetingCommandHandler(
        repository=meeting_repo,
        uow=fake_uow,
        user_query=user_query,
    )

    result = await handler.execute(
        data=MeetingCreate(
            title="Tự học nhóm Python",
            start_time=datetime(2026, 11, 6, 12, 0, tzinfo=UTC),
            end_time=datetime(2026, 11, 6, 14, 0, tzinfo=UTC),
            trainer_ids=[],
            trainee_ids=[31, 32, 33],
        ),
        creator_id=2,
    )

    assert result.id == 106
    assert result.created_by == 2
    assert result.trainers == []
    meeting = created_meetings[0]
    assert len(meeting.trainers) == 0
    assert {p.user_id for p in meeting.trainees} == {31, 32, 33}
