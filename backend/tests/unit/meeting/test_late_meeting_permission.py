from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.meeting.domain.entity import Meeting, MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    PunctualityStatus,
)
from app.permission_request.application.create_permission_request_use_case import (
    CreatePermissionRequestUseCase,
)
from app.permission_request.application.delete_permission_request_use_case import (
    DeletePermissionRequestUseCase,
)
from app.permission_request.application.restore_permission_request_use_case import (
    RestorePermissionRequestUseCase,
)
from app.permission_request.application.strategies import (
    AbsenceStrategy,
    LateStrategy,
    PermissionStrategyRegistry,
)
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import AbsencePayload, LatePayload
from app.permission_request.domain.value_objects import RequestCategory


def _build_future_meeting(
    meeting_id: int = 10,
    participants: list[MeetingParticipant] | None = None,
) -> Meeting:
    return Meeting(
        id=meeting_id,
        title="Buổi sinh hoạt AI",
        start_time=datetime(2026, 12, 15, 8, 30, tzinfo=UTC),
        end_time=datetime(2026, 12, 15, 11, 0, tzinfo=UTC),
        participants=participants
        if participants is not None
        else [MeetingParticipant(user_id=1, meeting_id=meeting_id)],
    )


def test_permission_request_validate_late_success():
    """Kiểm tra đơn xin đi trễ hợp lệ qua LateStrategy."""
    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = _build_future_meeting()
    permission_repo = MagicMock()
    permission_repo.get_active_meeting_requests.return_value = []
    participant_repo = MagicMock()
    strategy = LateStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
    )

    req = PermissionRequest(
        created_by=1,
        note="Kẹt xe đến trễ 30 phút",
        payload=LatePayload(
            meeting_id=10,
            start_time=datetime(2026, 12, 15, 9, 0, tzinfo=UTC),
        ),
    )

    strategy.validate(req, now=datetime(2026, 12, 15, 8, 0, tzinfo=UTC))


def test_permission_request_validate_late_meeting_started_or_ended():
    """Không thể xin trễ từ thời điểm buổi sinh hoạt đã bắt đầu."""
    now = datetime(2026, 10, 31, 8, 35, tzinfo=UTC)
    meeting_repo = MagicMock()
    meeting = Meeting(
        id=10,
        title="Buổi sinh hoạt AI",
        start_time=datetime(2026, 10, 31, 8, 30, tzinfo=UTC),
        end_time=datetime(2026, 10, 31, 11, 0, tzinfo=UTC),
        participants=[MeetingParticipant(user_id=1, meeting_id=10)],
    )
    meeting_repo.get_by_id.return_value = meeting
    permission_repo = MagicMock()
    permission_repo.get_active_meeting_requests.return_value = []
    strategy = LateStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=MagicMock(),
    )

    req = PermissionRequest(
        created_by=1,
        note="Đi trễ",
        payload=LatePayload(
            meeting_id=10,
            start_time=datetime(2026, 10, 31, 9, 0, tzinfo=UTC),
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        strategy.validate(req, now=now)
    assert exc_info.value.status_code == 400
    assert "đã bắt đầu" in exc_info.value.detail


def test_permission_request_validate_late_before_meeting_start():
    """Giờ đến dự kiến không được trước khi meeting bắt đầu."""
    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = _build_future_meeting()
    permission_repo = MagicMock()
    permission_repo.get_active_meeting_requests.return_value = []
    strategy = LateStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=MagicMock(),
    )

    req = PermissionRequest(
        created_by=1,
        note="Đi trễ",
        payload=LatePayload(
            meeting_id=10,
            start_time=datetime(2026, 12, 15, 8, 15, tzinfo=UTC),
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        strategy.validate(req, now=datetime(2026, 12, 15, 8, 0, tzinfo=UTC))
    assert exc_info.value.status_code == 400
    assert "Thời gian dự kiến đến phải sau giờ bắt đầu" in exc_info.value.detail


def test_permission_request_validate_late_after_meeting_end():
    """Giờ đến dự kiến không được sau khi meeting đã kết thúc."""
    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = _build_future_meeting()
    permission_repo = MagicMock()
    permission_repo.get_active_meeting_requests.return_value = []
    strategy = LateStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=MagicMock(),
    )

    req = PermissionRequest(
        created_by=1,
        note="Đi trễ",
        payload=LatePayload(
            meeting_id=10,
            start_time=datetime(2026, 12, 15, 11, 15, tzinfo=UTC),
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        strategy.validate(req, now=datetime(2026, 12, 15, 8, 0, tzinfo=UTC))
    assert exc_info.value.status_code == 400
    assert (
        "Thời gian dự kiến đến không được vượt quá lúc kết thúc buổi họp"
        in exc_info.value.detail
    )


def test_late_and_absence_validate_rejects_non_participant_checked_in_and_conflict():
    """Chặn người ngoài danh sách, người đã check-in, hoặc trùng/xung đột đơn ABSENCE/LATE."""
    now = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)
    meeting_repo = MagicMock()
    permission_repo = MagicMock()
    participant_repo = MagicMock()

    # 1. User không thuộc danh sách tham gia
    meeting_repo.get_by_id.return_value = _build_future_meeting(participants=[])
    permission_repo.get_active_meeting_requests.return_value = []
    late_strategy = LateStrategy(permission_repo, meeting_repo, participant_repo)
    absence_strategy = AbsenceStrategy(permission_repo, meeting_repo, participant_repo)

    late_req = PermissionRequest(
        created_by=1,
        note="Đi trễ",
        payload=LatePayload(
            meeting_id=10, start_time=datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
        ),
    )
    abs_req = PermissionRequest(
        created_by=1,
        note="Vắng",
        payload=AbsencePayload(meeting_id=10),
    )

    for strategy, req in [(late_strategy, late_req), (absence_strategy, abs_req)]:
        with pytest.raises(HTTPException) as exc_info:
            strategy.validate(req, now=now)
        assert exc_info.value.status_code == 400
        assert "không thuộc danh sách tham gia" in exc_info.value.detail

    # 2. User đã check-in
    checked_in_p = MeetingParticipant(
        user_id=1,
        meeting_id=10,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.CARD,
        check_in_at=datetime(2026, 12, 15, 8, 20, tzinfo=UTC),
    )
    meeting_repo.get_by_id.return_value = _build_future_meeting(
        participants=[checked_in_p]
    )
    for strategy, req in [(late_strategy, late_req), (absence_strategy, abs_req)]:
        with pytest.raises(HTTPException) as exc_info:
            strategy.validate(req, now=now)
        assert exc_info.value.status_code == 400
        assert "đã điểm danh" in exc_info.value.detail

    # 3. Đã có đơn ABSENCE/LATE khác đang hiệu lực
    meeting_repo.get_by_id.return_value = _build_future_meeting()
    permission_repo.get_active_meeting_requests.return_value = [
        PermissionRequest(
            id=99,
            created_by=1,
            note="Existing",
            payload=AbsencePayload(meeting_id=10),
        )
    ]
    for strategy, req in [(late_strategy, late_req), (absence_strategy, abs_req)]:
        with pytest.raises(HTTPException) as exc_info:
            strategy.validate(req, now=now)
        assert exc_info.value.status_code == 400
        assert "đã có đơn" in exc_info.value.detail


def test_participant_check_in_on_time_with_late_permission():
    """Học viên có đơn xin trễ nhưng thực tế đến đúng giờ -> CHECKED_IN + ON_TIME."""
    meeting = _build_future_meeting()
    meeting.start_time = datetime(2026, 10, 31, 8, 30, tzinfo=UTC)
    meeting.end_time = datetime(2026, 10, 31, 11, 0, tzinfo=UTC)
    participant = MeetingParticipant(user_id=1, meeting_id=10)
    check_in_time = datetime(2026, 10, 31, 8, 25, tzinfo=UTC)

    success, _msg, is_late = participant.record_check_in(
        meeting=meeting,
        check_in_time=check_in_time,
        method=CheckInMethod.CARD,
        late_expected_arrival=datetime(2026, 10, 31, 9, 0, tzinfo=UTC),
    )

    assert success is True
    assert is_late is False
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.ON_TIME


def test_participant_check_in_late_with_late_permission():
    """Học viên có đơn xin trễ và đến trong hạn dự kiến -> CHECKED_IN + LATE_EXCUSED."""
    meeting = _build_future_meeting()
    meeting.start_time = datetime(2026, 10, 31, 8, 30, tzinfo=UTC)
    meeting.end_time = datetime(2026, 10, 31, 11, 0, tzinfo=UTC)
    participant = MeetingParticipant(user_id=1, meeting_id=10)
    check_in_time = datetime(2026, 10, 31, 8, 45, tzinfo=UTC)

    success, _msg, is_late = participant.record_check_in(
        meeting=meeting,
        check_in_time=check_in_time,
        method=CheckInMethod.FACE,
        late_expected_arrival=datetime(2026, 10, 31, 9, 0, tzinfo=UTC),
    )

    assert success is True
    assert is_late is True
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.LATE_EXCUSED


@pytest.mark.asyncio
async def test_create_permission_request_use_case_late_keeps_not_checked_in():
    """Tạo đơn LATE không làm sai lệch attendance_status (giữ NOT_CHECKED_IN + PENDING)."""
    repo = MagicMock()
    repo.get_active_meeting_requests.return_value = []
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    meeting = _build_future_meeting(
        meeting_id=5,
        participants=[MeetingParticipant(user_id=12, meeting_id=5)],
    )
    # Dùng mốc thời gian tương lai để không phụ thuộc ngày chạy test.
    now = datetime.now(UTC)
    meeting.start_time = now + timedelta(hours=1)
    meeting.end_time = now + timedelta(hours=3)

    def mock_save(req):
        req.id = 99
        return req

    meeting_repo.get_by_id.return_value = meeting
    repo.save.side_effect = mock_save

    strategy = LateStrategy(
        permission_repo=repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
    )
    strategy_registry = PermissionStrategyRegistry([strategy])

    uc = CreatePermissionRequestUseCase(
        repo=repo,
        strategy_registry=strategy_registry,
        event_bus=event_bus,
    )

    result = await uc.execute(
        category=RequestCategory.LATE,
        note="Đến muộn 20p",
        meeting_id=5,
        start_time=now + timedelta(hours=1, minutes=20),
        user_id=12,
    )

    assert result.category == RequestCategory.LATE
    participant_repo.save.assert_not_called()


def test_delete_late_when_already_checked_in_preserves_check_in_and_recomputes():
    """Xóa đơn LATE khi đã check-in trễ vẫn giữ CHECKED_IN + check_in_at, tính lại thành LATE_UNEXCUSED."""
    meeting = _build_future_meeting(meeting_id=5)
    check_in_at = datetime(2026, 12, 15, 8, 45, tzinfo=UTC)
    participant = MeetingParticipant(
        id=1,
        user_id=1,
        meeting_id=5,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.LATE_EXCUSED,
        check_in_method=CheckInMethod.CARD,
        check_in_at=check_in_at,
    )
    repo = MagicMock()
    req = PermissionRequest(
        id=77,
        created_by=1,
        note="Xin trễ",
        payload=LatePayload(
            meeting_id=5,
            start_time=datetime(2026, 12, 15, 9, 0, tzinfo=UTC),
        ),
    )
    repo.get_by_id.return_value = req
    repo.get_active_meeting_requests.return_value = []
    repo.delete.return_value = True

    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = meeting
    participant_repo = MagicMock()
    participant_repo.get_by_meeting_and_user.return_value = participant

    strategy = LateStrategy(repo, meeting_repo, participant_repo)
    uc = DeletePermissionRequestUseCase(
        repo=repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    deleted = uc.execute(77)
    assert deleted is True
    assert participant.attendance_status == AttendanceStatus.CHECKED_IN
    assert participant.check_in_at == check_in_at
    assert participant.punctuality_status == PunctualityStatus.LATE_UNEXCUSED
    participant_repo.save.assert_called_once_with(participant)


@pytest.mark.asyncio
async def test_restore_permission_request_revalidates_and_blocks_expired():
    """Khôi phục đơn đã xóa phải chạy lại validate; chặn nếu buổi họp đã bắt đầu."""
    past_meeting = Meeting(
        id=10,
        title="Đã bắt đầu",
        start_time=datetime(2020, 1, 1, 8, 0, tzinfo=UTC),
        end_time=datetime(2020, 1, 1, 10, 0, tzinfo=UTC),
        participants=[MeetingParticipant(user_id=1, meeting_id=10)],
    )
    deleted_req = PermissionRequest(
        id=50,
        created_by=1,
        note="Xin vắng",
        payload=AbsencePayload(meeting_id=10),
        is_deleted=True,
    )
    repo = MagicMock()
    repo.get_by_id_including_deleted.return_value = deleted_req
    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = past_meeting
    participant_repo = MagicMock()

    strategy = AbsenceStrategy(repo, meeting_repo, participant_repo)
    uc = RestorePermissionRequestUseCase(
        repo=repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    with pytest.raises(HTTPException) as exc_info:
        await uc.execute(50)
    assert exc_info.value.status_code == 400
    repo.restore.assert_not_called()


@pytest.mark.asyncio
async def test_restore_absence_request_valid_applies_on_created():
    """Khôi phục đơn ABSENCE hợp lệ khôi phục và đồng bộ ABSENT_EXCUSED."""
    participant = MeetingParticipant(id=1, user_id=1, meeting_id=10)
    future_meeting = _build_future_meeting(meeting_id=10, participants=[participant])
    now = datetime.now(UTC)
    future_meeting.start_time = now + timedelta(days=1)
    future_meeting.end_time = now + timedelta(days=1, hours=2)
    deleted_req = PermissionRequest(
        id=51,
        created_by=1,
        note="Xin vắng",
        payload=AbsencePayload(meeting_id=10),
        is_deleted=True,
    )
    restored_req = deleted_req.model_copy(update={"is_deleted": False})

    repo = MagicMock()
    repo.get_by_id_including_deleted.return_value = deleted_req
    repo.get_active_meeting_requests.return_value = []
    repo.restore.return_value = restored_req

    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = future_meeting
    participant_repo = MagicMock()
    participant_repo.get_by_meeting_and_user.return_value = participant

    strategy = AbsenceStrategy(repo, meeting_repo, participant_repo)
    uc = RestorePermissionRequestUseCase(
        repo=repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    res = await uc.execute(51)
    assert res is not None
    assert res.is_deleted is False
    assert participant.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert participant.punctuality_status == PunctualityStatus.ABSENT_EXCUSED
    participant_repo.save.assert_called_once_with(participant)
