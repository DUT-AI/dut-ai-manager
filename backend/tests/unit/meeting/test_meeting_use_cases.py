import asyncio
from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from app.meeting.domain.events import (
    ParticipantAbsenceRecorded,
    ParticipantCheckedIn,
    ParticipantCheckedOut,
    ParticipantLateRecorded,
)

import app.homework.infrastructure.model  # noqa: F401
import app.permission_request.infrastructure.model  # noqa: F401
import app.user.infrastructure.model  # noqa: F401
import app.violation.infrastructure.model  # noqa: F401
from app.meeting.application import (
    BatchCheckInParticipantsUseCase,
    CheckMeetingAttendanceUseCase,
    GetMeetingsUseCase,
    UpdateParticipantStatusUseCase,
)
from app.meeting.domain.constants import MEETING_ATTENDANCE_CHECK_DELAY_DAYS
from app.meeting.domain.entity import Meeting, MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.meeting.schemas import MeetingDetailResponse
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import AbsencePayload, LatePayload
from app.permission_request.domain.value_objects import RequestCategory
from app.shared.application.response import BadRequestException


def test_check_meeting_attendance_decoupled_job():
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    permission_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    start_time = datetime(2026, 9, 10, 11, 0, tzinfo=UTC)
    end_time = datetime(2026, 9, 10, 14, 0, tzinfo=UTC)

    # 1. Chưa check-in, không đơn -> ABSENT + ABSENT_UNEXCUSED + ParticipantAbsenceRecorded
    p_no_checkin = MeetingParticipant(id=1, user_id=101)

    # 2. Check-in đúng giờ trong 5m grace -> auto checkout, ON_TIME, không event
    p_ontime = MeetingParticipant(
        id=2,
        user_id=102,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.CARD,
        check_in_at=start_time + timedelta(minutes=2),
    )

    # 3. Check-in trễ không phép -> auto checkout, LATE_UNEXCUSED + ParticipantLateRecorded
    p_late = MeetingParticipant(
        id=3,
        user_id=103,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_UNEXCUSED,
        check_in_method=CheckInMethod.FACE,
        check_in_at=start_time + timedelta(minutes=20),
    )

    # 4. Check-in trễ có đơn hợp lệ -> auto checkout, giữ LATE_EXCUSED, không event
    p_late_excused = MeetingParticipant(
        id=4,
        user_id=104,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_EXCUSED,
        check_in_method=CheckInMethod.CARD,
        check_in_at=start_time + timedelta(minutes=15),
    )

    # 5. Admin chỉnh tay ABSENT_EXCUSED (không có đơn) -> Job 23:59 tôn trọng hoàn toàn
    p_manual_absent_excused = MeetingParticipant(
        id=5,
        user_id=105,
        attendance_status=AttendanceStatus.ABSENT,
        punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
        is_manual_override=True,
    )

    # 6. Admin điểm danh nhanh (is_manual_override=True) -> không bị phạt trễ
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

    meeting_repo.get_by_date.return_value = [dummy_meeting]
    permission_repo.get_active_meeting_requests_by_meeting.return_value = [
        PermissionRequest(
            id=50,
            note="Xin đi trễ",
            created_by=104,
            payload=LatePayload(
                meeting_id=10,
                start_time=start_time + timedelta(minutes=20),
            ),
        )
    ]

    use_case = CheckMeetingAttendanceUseCase(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        permission_repo=permission_repo,
        event_bus=event_bus,
    )

    events_count = asyncio.run(use_case.execute(target_date=date(2026, 9, 10)))

    assert events_count == 2
    assert event_bus.publish.call_count == 2

    published_events = [call[0][0] for call in event_bus.publish.call_args_list]
    absence_events = [
        e for e in published_events if isinstance(e, ParticipantAbsenceRecorded)
    ]
    late_events = [
        e for e in published_events if isinstance(e, ParticipantLateRecorded)
    ]

    assert [e.user_id for e in absence_events] == [101]
    assert [e.user_id for e in late_events] == [103]

    assert p_no_checkin.attendance_status == AttendanceStatus.ABSENT
    assert p_no_checkin.punctuality_status == PunctualityStatus.ABSENT_UNEXCUSED
    assert p_ontime.attendance_status == AttendanceStatus.CHECKED_OUT
    assert p_ontime.punctuality_status == PunctualityStatus.ON_TIME
    assert p_ontime.check_out_at == end_time
    assert p_late.attendance_status == AttendanceStatus.CHECKED_OUT
    assert p_late.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
    assert p_late_excused.attendance_status == AttendanceStatus.CHECKED_OUT
    assert p_late_excused.punctuality_status == PunctualityStatus.LATE_EXCUSED
    assert p_manual_absent_excused.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    assert p_manual_checked_in.attendance_status == AttendanceStatus.CHECKED_IN
    assert p_manual_checked_in.punctuality_status == PunctualityStatus.ON_TIME


def test_check_meeting_attendance_default_target_date_delays_2_days():
    """Khi target_date is None, CheckMeetingAttendanceUseCase tự động quét (today - 2 ngày) theo VN_TZ."""
    meeting_repo = MagicMock()
    meeting_repo.get_by_date.return_value = []
    participant_repo = MagicMock()
    permission_repo = MagicMock()
    event_bus = MagicMock()

    use_case = CheckMeetingAttendanceUseCase(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        permission_repo=permission_repo,
        event_bus=event_bus,
    )

    now_vn = datetime.now(UTC).astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
    expected_target_date = now_vn.date() - timedelta(
        days=MEETING_ATTENDANCE_CHECK_DELAY_DAYS
    )

    asyncio.run(use_case.execute())

    meeting_repo.get_by_date.assert_called_once_with(expected_target_date)


def test_meeting_repository_save_hard_deletes_removed_participants():
    """Kiểm tra ParticipantRepository.remove_participant thực hiện session.delete trực tiếp."""
    from app.meeting.infrastructure.repository import ParticipantRepository

    from app.meeting.infrastructure.model import (
        MeetingParticipant as ORMParticipant,
    )

    session = MagicMock()
    orm_p = ORMParticipant(id=2, meeting_id=10, user_id=102)
    session.scalars.return_value.first.return_value = orm_p

    repo = ParticipantRepository(session=session)
    result = repo.remove_participant(meeting_id=10, user_id=102)

    assert result is True
    session.delete.assert_called_once_with(orm_p)
    session.flush.assert_called_once()


def test_meeting_mapping_participants():
    """Kiểm tra Meeting.to_entity() và MeetingRepository._to_domain() map đầy đủ danh sách participant."""
    from app.meeting.infrastructure.repository import MeetingRepository

    from app.meeting.infrastructure.model import (
        Meeting as ORMMeeting,
    )
    from app.meeting.infrastructure.model import (
        MeetingParticipant as ORMParticipant,
    )

    orm_p1 = ORMParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        attendance_status=AttendanceStatus.NOT_CHECKED_IN,
        punctuality_status=PunctualityStatus.PENDING,
        is_manual_override=False,
    )
    orm_p2 = ORMParticipant(
        id=2,
        meeting_id=10,
        user_id=102,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.CARD,
        is_manual_override=False,
    )

    orm_meeting = ORMMeeting(
        id=10,
        title="Test Meeting",
        start_time=datetime(2026, 9, 10, 11, 0, tzinfo=UTC),
        end_time=datetime(2026, 9, 10, 13, 0, tzinfo=UTC),
    )
    orm_meeting.participants = [orm_p1, orm_p2]

    entity = orm_meeting.to_entity()
    assert len(entity.participants) == 2
    assert {p.user_id for p in entity.participants} == {101, 102}

    session = MagicMock()
    repo = MeetingRepository(session=session)
    domain = repo._to_domain(orm_meeting)
    assert len(domain.participants) == 2
    assert {p.user_id for p in domain.participants} == {101, 102}


def test_update_meeting_preserves_participant_attendance_status():
    """Kiểm tra UpdateMeetingUseCase không reset trạng thái điểm danh của participant cũ khi cập nhật meeting."""
    from app.meeting.application.update_meeting_use_case import UpdateMeetingUseCase

    from app.meeting.schemas import MeetingUpdate

    repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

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

    p102 = MeetingParticipant(
        id=2,
        meeting_id=10,
        user_id=102,
        role=ParticipantRole.TRAINEE,
    )
    p101_updated = MeetingParticipant(
        id=1,
        meeting_id=10,
        user_id=101,
        role=ParticipantRole.TRAINER,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.FACE,
        check_in_at=check_in_dt,
        link_image="https://example.com/face.jpg",
    )

    refreshed_meeting = Meeting(
        id=10,
        title="New Title",
        start_time=datetime(2026, 9, 10, 11, 0, tzinfo=UTC),
        end_time=datetime(2026, 9, 10, 13, 0, tzinfo=UTC),
        participants=[p101_updated, p102],
    )

    repo.get_with_participants.side_effect = [domain_meeting, refreshed_meeting]
    repo.save.side_effect = lambda m: m

    use_case = UpdateMeetingUseCase(
        repo=repo,
        participant_repo=participant_repo,
        duty_repo=MagicMock(),
        event_bus=event_bus,
    )

    update_data = MeetingUpdate(
        title="New Title",
        trainer_ids=[101],
        trainee_ids=[102],
    )

    updated_meeting = asyncio.run(use_case.execute(meeting_id=10, data=update_data))

    participant_repo.sync_meeting_participants.assert_called_once_with(
        meeting_id=10,
        new_trainers={101},
        new_trainees={102},
    )
    p101 = next(p for p in updated_meeting.participants if p.user_id == 101)
    assert p101.role == ParticipantRole.TRAINER
    assert p101.attendance_status == AttendanceStatus.CHECKED_IN
    assert p101.punctuality_status == PunctualityStatus.ON_TIME
    assert p101.check_in_method == CheckInMethod.FACE

    p102_res = next(p for p in updated_meeting.participants if p.user_id == 102)
    assert p102_res.role == ParticipantRole.TRAINEE
    assert p102_res.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert p102_res.punctuality_status == PunctualityStatus.PENDING


def test_update_meeting_without_user_ids_preserves_participants():
    """Kiểm tra UpdateMeetingUseCase không làm mất participants khi không truyền user_ids."""
    from app.meeting.application.update_meeting_use_case import UpdateMeetingUseCase

    from app.meeting.schemas import MeetingUpdate

    repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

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
    refreshed_meeting = domain_meeting.model_copy(update={"title": "Updated Title Only"})

    repo.get_with_participants.side_effect = [domain_meeting, refreshed_meeting]
    repo.save.side_effect = lambda m: m

    use_case = UpdateMeetingUseCase(
        repo=repo,
        participant_repo=participant_repo,
        duty_repo=MagicMock(),
        event_bus=event_bus,
    )

    updated_meeting = asyncio.run(
        use_case.execute(meeting_id=10, data=MeetingUpdate(title="Updated Title Only"))
    )

    participant_repo.sync_meeting_participants.assert_not_called()
    assert updated_meeting.title == "Updated Title Only"
    assert updated_meeting.participants[0].attendance_status == AttendanceStatus.CHECKED_IN


def test_participant_repository_save_persists_all_fields():
    """Kiểm tra ParticipantRepository.save ánh xạ và lưu đầy đủ 6 trường mới."""
    from app.meeting.infrastructure.repository import ParticipantRepository

    from app.meeting.infrastructure.model import MeetingParticipant as ORMParticipant

    session = MagicMock()
    orm_p = ORMParticipant(id=1, meeting_id=10, user_id=101)
    session.get.return_value = orm_p

    repo = ParticipantRepository(session=session)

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
    )

    saved = repo.save(domain_p)

    assert saved.id == 1
    assert orm_p.attendance_status == AttendanceStatus.CHECKED_OUT
    assert orm_p.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
    assert orm_p.check_in_method == CheckInMethod.FACE
    assert orm_p.is_manual_override is True
    assert orm_p.check_in_at == check_in_dt
    assert orm_p.check_out_at == check_out_dt
    assert orm_p.link_image == "https://minio/proof.jpg"
    assert orm_p.check_in_event_id == "evt_in_123"
    assert orm_p.check_out_event_id == "evt_out_456"
    session.add.assert_called_once_with(orm_p)
    session.flush.assert_called_once()


def test_checkin_use_case_face_with_late_permission_and_idempotency():
    """CheckInUseCase: FACE method, đối soát đơn LATE, và idempotency theo check_in_event_id."""
    from app.meeting.application.checkin_use_case import CheckInUseCase

    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    permission_repo = MagicMock()
    minio_service = MagicMock()
    minio_service.upload_file = AsyncMock(return_value="https://minio/bulk_face.jpg")
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    meeting_start = datetime(2026, 10, 30, 12, 0, tzinfo=UTC)
    meeting_end = datetime(2026, 10, 30, 14, 0, tzinfo=UTC)
    check_in_time = datetime(2026, 10, 30, 12, 18, tzinfo=UTC)

    dummy_meeting = Meeting(
        id=10,
        title="Buổi sinh hoạt DDD",
        start_time=meeting_start,
        end_time=meeting_end,
    )
    meeting_repo.get_domain_for_check_in.return_value = dummy_meeting

    participant = MeetingParticipant(id=1, meeting_id=10, user_id=101)
    participant_repo.find_all_check_in_participations.return_value = [participant]
    participant_repo.save.side_effect = lambda p: p
    permission_repo.get_active_meeting_requests.return_value = [
        PermissionRequest(
            id=77,
            note="Xin đi trễ",
            created_by=101,
            payload=LatePayload(
                meeting_id=10,
                start_time=datetime(2026, 10, 30, 12, 20, tzinfo=UTC),
            ),
        )
    ]

    mock_image = MagicMock()
    mock_image.read = AsyncMock(return_value=b"fake-image-bytes")
    mock_image.filename = "cam.jpg"
    mock_image.content_type = "image/jpeg"

    uc = CheckInUseCase(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        permission_repo=permission_repo,
        minio_service=minio_service,
        event_bus=event_bus,
    )

    updated_participants, _ = asyncio.run(
        uc.execute(
            user_ids=[101],
            image=mock_image,
            client_time="2026-10-30T12:18:00Z",
            client_event_id="evt_bulk_99",
        )
    )

    assert len(updated_participants) == 1
    p = updated_participants[0]
    assert p.attendance_status == AttendanceStatus.CHECKED_IN
    assert p.punctuality_status == PunctualityStatus.LATE_EXCUSED
    assert p.check_in_method == CheckInMethod.FACE
    assert p.check_in_at == check_in_time
    assert p.link_image == "https://minio/bulk_face.jpg"
    assert p.check_in_event_id == "evt_bulk_99"
    event_bus.publish.assert_called_once()
    published_event = event_bus.publish.call_args[0][0]
    assert isinstance(published_event, ParticipantCheckedIn)
    assert published_event.is_late is True

    # Retry with same client_event_id -> idempotent, no extra save/publish
    event_bus.publish.reset_mock()
    participant_repo.save.reset_mock()
    asyncio.run(
        uc.execute(
            user_ids=[101],
            image=mock_image,
            client_time="2026-10-30T12:25:00Z",
            client_event_id="evt_bulk_99",
        )
    )
    participant_repo.save.assert_not_called()
    event_bus.publish.assert_not_called()


def test_checkin_with_card_use_case_late_excused_and_duplicate_guard():
    """CheckInWithCardUseCase: CARD method + đối soát LATE + chặn quẹt lặp khi LATE_EXCUSED."""
    from app.meeting.application.checkin_with_card_use_case import (
        CheckInWithCardUseCase,
    )

    user_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    permission_repo = MagicMock()
    tts_service = MagicMock()
    tts_service.synthesize_with_cache = AsyncMock(return_value=b"RIFF_FAKE_AUDIO_BYTES")
    minio_service = MagicMock()
    minio_service.get_file = AsyncMock(return_value=None)
    minio_service.upload_file = AsyncMock(return_value="https://minio/tts.wav")
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    now = datetime.now(UTC)
    meeting_start = now - timedelta(minutes=15)
    meeting_end = now + timedelta(minutes=90)

    dummy_user = MagicMock()
    dummy_user.id = 101
    dummy_user.name = "Nguyen Van A"
    user_repo.get_summary_by_card_code.return_value = dummy_user

    dummy_meeting = Meeting(
        id=10,
        title="Buổi sinh hoạt Card",
        start_time=meeting_start,
        end_time=meeting_end,
    )
    meeting_repo.get_domain_for_check_in.return_value = dummy_meeting

    participant = MeetingParticipant(id=1, meeting_id=10, user_id=101)
    participant_repo.find_check_in_participation.return_value = participant
    participant_repo.save.side_effect = lambda p: p
    permission_repo.get_active_meeting_requests.return_value = [
        PermissionRequest(
            id=88,
            note="Xin đi trễ",
            created_by=101,
            payload=LatePayload(
                meeting_id=10,
                start_time=now + timedelta(minutes=10),
            ),
        )
    ]

    uc = CheckInWithCardUseCase(
        user_repo=user_repo,
        participant_repo=participant_repo,
        meeting_repo=meeting_repo,
        permission_repo=permission_repo,
        tts_service=tts_service,
        minio_service=minio_service,
        event_bus=event_bus,
    )

    msg, audio = asyncio.run(uc.execute(card_code="CARD_123456"))

    assert "thành công" in msg
    assert audio == b"RIFF_FAKE_AUDIO_BYTES"
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.LATE_EXCUSED
    assert participant.check_in_method == CheckInMethod.CARD
    assert participant.check_in_at is not None
    event_bus.publish.assert_called_once()

    # Second card tap while already CHECKED_IN + LATE_EXCUSED -> duplicate message, no save/publish
    participant_repo.save.reset_mock()
    event_bus.publish.reset_mock()
    msg_dup, _ = asyncio.run(uc.execute(card_code="CARD_123456"))
    assert "đã điểm danh" in msg_dup
    participant_repo.save.assert_not_called()
    event_bus.publish.assert_not_called()


def test_checkout_use_case_offline_window_and_preserves_punctuality():
    """CheckOutUseCase: dùng client_time để tìm buổi họp offline, tách check_out_event_id, giữ LATE_UNEXCUSED."""
    from app.meeting.application.checkout_use_case import CheckOutUseCase

    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    offline_ci = datetime(2026, 10, 30, 12, 15, tzinfo=UTC)
    offline_co = datetime(2026, 10, 30, 13, 55, tzinfo=UTC)
    meeting = Meeting(
        id=10,
        title="Offline Sync Meeting",
        start_time=datetime(2026, 10, 30, 12, 0, tzinfo=UTC),
        end_time=datetime(2026, 10, 30, 14, 0, tzinfo=UTC),
    )
    meeting_repo.get_domain_for_check_in.return_value = meeting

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
    participant_repo.find_all_participations_in_time_window.return_value = [participant]
    participant_repo.save.side_effect = lambda p: p

    uc = CheckOutUseCase(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    updated = asyncio.run(
        uc.execute(
            user_id=101,
            client_time="2026-10-30T13:55:00Z",
            client_event_id="evt_co_1",
        )
    )

    participant_repo.find_all_participations_in_time_window.assert_called_once_with(
        101,
        offline_co - timedelta(minutes=30),
        offline_co + timedelta(minutes=30),
        offline_co,
    )
    assert len(updated) == 1
    res = updated[0]
    assert res.attendance_status == AttendanceStatus.CHECKED_OUT
    assert res.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
    assert res.check_in_method == CheckInMethod.FACE
    assert res.check_in_event_id == "evt_ci_1"
    assert res.check_out_event_id == "evt_co_1"
    assert res.check_out_at == offline_co
    event_bus.publish.assert_called_once()
    assert isinstance(event_bus.publish.call_args[0][0], ParticipantCheckedOut)


def test_update_participant_status_manual_override_and_reset():
    """UpdateParticipantStatusUseCase: ma trận hợp lệ, check_in_method=ADMIN, từ chối tổ hợp sai, và reset."""
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    permission_repo = MagicMock()

    meeting_start = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
    meeting_end = datetime(2026, 11, 1, 14, 0, tzinfo=UTC)
    dummy_meeting = Meeting(
        id=833,
        title="Manual Override Meeting",
        start_time=meeting_start,
        end_time=meeting_end,
    )
    meeting_repo.get_by_id.return_value = dummy_meeting
    participant_repo.save.side_effect = lambda p: p

    participant = MeetingParticipant(id=1, meeting_id=833, user_id=10)
    participant_repo.get_by_meeting_and_user.return_value = participant
    permission_repo.get_active_meeting_requests.return_value = []

    uc = UpdateParticipantStatusUseCase(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        permission_repo=permission_repo,
    )

    # 1. Mark present -> ADMIN + is_manual_override=True + default start_time
    res = uc.execute(
        meeting_id=833,
        user_id=10,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )
    assert res.attendance_status == AttendanceStatus.CHECKED_IN
    assert res.punctuality_status == PunctualityStatus.ON_TIME
    assert res.check_in_method == CheckInMethod.ADMIN
    assert res.is_manual_override is True
    assert res.check_in_at == meeting_start

    # 2. Invalid combination -> 400 BadRequestException
    with pytest.raises(BadRequestException) as exc_info:
        uc.execute(
            meeting_id=833,
            user_id=10,
            attendance_status=AttendanceStatus.CHECKED_IN,
            punctuality_status=PunctualityStatus.ABSENT_EXCUSED,
        )
    assert exc_info.value.status_code == 400

    # 3. Reset to NOT_CHECKED_IN + PENDING with active ABSENCE permission -> ABSENT_EXCUSED
    permission_repo.get_active_meeting_requests.return_value = [
        PermissionRequest(
            id=91,
            note="Xin vắng",
            created_by=10,
            payload=AbsencePayload(meeting_id=833),
        )
    ]
    res_reset = uc.execute(
        meeting_id=833,
        user_id=10,
        attendance_status=AttendanceStatus.NOT_CHECKED_IN,
        punctuality_status=PunctualityStatus.PENDING,
    )
    assert res_reset.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert res_reset.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    assert res_reset.check_in_at is None
    assert res_reset.check_in_method is None
    assert res_reset.is_manual_override is False


def test_batch_check_in_participants_use_case():
    """BatchCheckInParticipantsUseCase: điểm danh hàng loạt ADMIN + is_manual_override=True, bỏ qua ABSENT_EXCUSED."""
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    participant_repo.save.side_effect = lambda p: p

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
    meeting_repo.get_by_id.return_value = dummy_meeting

    uc = BatchCheckInParticipantsUseCase(
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
    )

    updated = uc.execute(meeting_id=20, user_ids=None)

    assert len(updated) == 1
    assert updated[0].user_id == 101
    assert updated[0].attendance_status == AttendanceStatus.CHECKED_IN
    assert updated[0].punctuality_status == PunctualityStatus.ON_TIME
    assert updated[0].check_in_method == CheckInMethod.ADMIN
    assert updated[0].is_manual_override is True
    assert p_absent_excused.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert p_absent_excused.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    assert p_already_in.check_in_method == CheckInMethod.CARD


def test_get_meetings_use_case_detail_attaches_pending_late_permission():
    """GetMeetingsUseCase.get_detail_by_id nạp batch đơn phép và gắn vào ParticipantResponse."""
    meeting_repo = MagicMock()
    permission_repo = MagicMock()

    start_time = datetime(2026, 12, 10, 7, 0, tzinfo=UTC)
    end_time = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
    expected_arrival = datetime(2026, 12, 10, 7, 20, tzinfo=UTC)

    p_late_req = MeetingParticipant(id=1, meeting_id=55, user_id=201)
    meeting = Meeting(
        id=55,
        title="Detail Test",
        start_time=start_time,
        end_time=end_time,
        created_at=start_time,
        updated_at=start_time,
        participants=[p_late_req],
    )
    meeting_repo.get_with_participants.return_value = meeting
    permission_repo.get_active_meeting_requests_by_meeting.return_value = [
        PermissionRequest(
            id=301,
            note="Xin đến trễ 20 phút",
            created_by=201,
            payload=LatePayload(meeting_id=55, start_time=expected_arrival),
        )
    ]

    uc = GetMeetingsUseCase(repo=meeting_repo, permission_repo=permission_repo)
    fetched_meeting, active_requests = uc.get_detail_by_id(55)
    detail_dto = MeetingDetailResponse.from_domain(
        fetched_meeting, active_requests=active_requests
    )

    assert len(detail_dto.trainees) == 1
    trainee_dto = detail_dto.trainees[0]
    assert trainee_dto.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert trainee_dto.punctuality_status == PunctualityStatus.PENDING
    assert trainee_dto.pending_permission_category == RequestCategory.LATE
    assert trainee_dto.expected_arrival_time == expected_arrival


def test_create_meeting_use_case_assigns_trainer_and_trainee_roles():
    """Kiểm tra CreateMeetingUseCase phân loại đúng vai trò Trainer và Trainee, khử trùng lặp ưu tiên Trainer."""
    from app.meeting.application.create_meeting_use_case import CreateMeetingUseCase

    repo = MagicMock()
    participant_repo = MagicMock()
    repo.get_concurrent_participants_count.return_value = 5

    def mock_save(m):
        m.id = 105
        return m

    repo.save.side_effect = mock_save
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()
    participant_repo.bulk_create.side_effect = lambda mid, parts: parts

    uc = CreateMeetingUseCase(
        repo=repo, participant_repo=participant_repo, event_bus=event_bus
    )

    meeting_start = datetime(2026, 11, 5, 12, 0, tzinfo=UTC)
    meeting_end = datetime(2026, 11, 5, 14, 0, tzinfo=UTC)

    meeting = asyncio.run(
        uc.execute(
            title="Buổi học AI & ML",
            start_time=meeting_start,
            end_time=meeting_end,
            trainer_ids=[10, 11],
            trainee_ids=[11, 21, 22],
            creator_id=1,
        )
    )

    assert meeting.created_by == 1
    assert len(meeting.participants) == 4
    assert {t.user_id for t in meeting.trainers} == {10, 11}
    assert {t.user_id for t in meeting.trainees} == {21, 22}


def test_create_meeting_use_case_allows_no_trainer():
    """Kiểm tra CreateMeetingUseCase cho phép tạo meeting không có Trainer (buổi tự học nhóm)."""
    from app.meeting.application.create_meeting_use_case import CreateMeetingUseCase

    repo = MagicMock()
    participant_repo = MagicMock()
    repo.get_concurrent_participants_count.return_value = 0

    def mock_save(m):
        m.id = 106
        return m

    repo.save.side_effect = mock_save
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()
    participant_repo.bulk_create.side_effect = lambda mid, parts: parts

    uc = CreateMeetingUseCase(
        repo=repo, participant_repo=participant_repo, event_bus=event_bus
    )

    meeting = asyncio.run(
        uc.execute(
            title="Tự học nhóm Python",
            start_time=datetime(2026, 11, 6, 12, 0, tzinfo=UTC),
            end_time=datetime(2026, 11, 6, 14, 0, tzinfo=UTC),
            trainer_ids=[],
            trainee_ids=[31, 32, 33],
            creator_id=2,
        )
    )

    assert meeting.created_by == 2
    assert len(meeting.trainers) == 0
    assert len(meeting.trainees) == 3
