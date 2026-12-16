import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

import app.homework.infrastructure.model  # noqa: F401
import app.permission_request.infrastructure.model  # noqa: F401
import app.user.infrastructure.model  # noqa: F401
import app.violation.infrastructure.model  # noqa: F401
from app.meeting.domain.entity import Meeting, MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.permission_request.application.create_permission_request_use_case import (
    CreatePermissionRequestUseCase,
)
from app.permission_request.application.delete_permission_request_use_case import (
    DeletePermissionRequestUseCase,
)
from app.permission_request.application.event_handlers import (
    MeetingParticipantJoinedNotificationHandler,
    PermissionRequestNotificationHandler,
)
from app.permission_request.application.restore_permission_request_use_case import (
    RestorePermissionRequestUseCase,
)
from app.permission_request.application.strategies import (
    JoinMeetingStrategy,
    PermissionStrategyRegistry,
)
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.events import (
    MeetingParticipantJoined,
    PermissionRequestCreated,
)
from app.permission_request.domain.payloads import JoinMeetingPayload
from app.permission_request.domain.value_objects import RequestCategory
from app.user.domain.entity import UserEntity as User


def _create_join_meeting_uc(
    permission_repo, meeting_repo, participant_repo=None, event_bus=None
):
    bus = event_bus or MagicMock()
    p_repo = participant_repo or MagicMock()
    strategy = JoinMeetingStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=p_repo,
        event_bus=bus,
    )
    registry = PermissionStrategyRegistry([strategy])
    return CreatePermissionRequestUseCase(
        repo=permission_repo,
        strategy_registry=registry,
        event_bus=bus,
    )


def _future_meeting(meeting_id: int = 42, user_ids: list[int] | None = None) -> Meeting:
    now = datetime.now(UTC)
    participant_ids = user_ids or []
    return Meeting(
        id=meeting_id,
        title="Sinh hoạt tuần 12 - Deep Learning",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=[
            MeetingParticipant(id=i + 1, user_id=uid, meeting_id=meeting_id)
            for i, uid in enumerate(participant_ids)
        ],
    )


@pytest.mark.asyncio
async def test_join_meeting_auto_approves_and_registers_participant():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    meeting = _future_meeting(meeting_id=42, user_ids=[99, 100])
    meeting_repo.get_by_id.return_value = meeting
    meeting_repo.get_meeting_with_lock.return_value = meeting
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    def _save_req(req):
        req.id = req.id or 1
        return req

    permission_repo.save.side_effect = _save_req

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    result = await use_case.execute(
        category=RequestCategory.JOIN_MEETING,
        note="Em muốn tham gia thêm buổi sinh hoạt tuần này",
        meeting_id=42,
        user_id=7,
    )

    # 1. PermissionRequest được lưu với payload JOIN_MEETING
    assert result.category == RequestCategory.JOIN_MEETING
    assert result.created_by == 7
    assert result.meeting_id == 42
    assert result.old_meeting_id is None
    assert result.homework_id is None
    assert result.start_time is None

    # 2. Ghi danh participant TRAINEE với trạng thái mặc định
    participant_repo.add_participant.assert_called_once()
    added_p = participant_repo.add_participant.call_args[0][0]
    assert added_p.user_id == 7
    assert added_p.meeting_id == 42
    assert added_p.role == ParticipantRole.TRAINEE
    assert added_p.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert added_p.punctuality_status == PunctualityStatus.PENDING

    # 3. Không gỡ khỏi bất kỳ buổi sinh hoạt nào khác
    participant_repo.remove_participant.assert_not_called()

    # 4. Phát cả MeetingParticipantJoined và PermissionRequestCreated
    assert event_bus.publish.call_count == 2
    published_types = [
        call[0][0].__class__ for call in event_bus.publish.call_args_list
    ]
    assert MeetingParticipantJoined in published_types
    assert PermissionRequestCreated in published_types


@pytest.mark.asyncio
async def test_join_meeting_rejects_when_user_already_participant():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()

    meeting = _future_meeting(meeting_id=42, user_ids=[7, 99])
    meeting_repo.get_meeting_with_lock.return_value = meeting

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.JOIN_MEETING,
            note="Đã có mặt rồi",
            meeting_id=42,
            user_id=7,
        )

    assert exc_info.value.status_code == 400
    assert "Bạn đã có mặt trong danh sách tham gia" in exc_info.value.detail
    permission_repo.save.assert_not_called()
    participant_repo.add_participant.assert_not_called()


@pytest.mark.asyncio
async def test_join_meeting_rejects_when_meeting_already_started():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    event_bus = MagicMock()

    now = datetime.now(UTC)
    started_meeting = Meeting(
        id=43,
        title="Buổi đã bắt đầu",
        start_time=now - timedelta(minutes=10),
        end_time=now + timedelta(hours=1),
        participants=[],
    )
    meeting_repo.get_meeting_with_lock.return_value = started_meeting

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.JOIN_MEETING,
            note="Xin vào muộn",
            meeting_id=43,
            user_id=7,
        )

    assert exc_info.value.status_code == 400
    assert "đã bắt đầu hoặc đã kết thúc" in exc_info.value.detail


@pytest.mark.asyncio
async def test_join_meeting_rejects_when_meeting_not_found():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    event_bus = MagicMock()
    meeting_repo.get_meeting_with_lock.return_value = None

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.JOIN_MEETING,
            note="Buổi không tồn tại",
            meeting_id=999,
            user_id=7,
        )

    assert exc_info.value.status_code == 404
    assert "Không tìm thấy buổi sinh hoạt đã chọn" in exc_info.value.detail


@pytest.mark.asyncio
async def test_join_meeting_requires_meeting_id():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    event_bus = MagicMock()

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.JOIN_MEETING,
            note="Thiếu buổi sinh hoạt",
            meeting_id=None,
            user_id=7,
        )

    assert exc_info.value.status_code == 400
    assert "Vui lòng chọn buổi sinh hoạt muốn tham gia" in exc_info.value.detail
    permission_repo.save.assert_not_called()


def test_delete_join_meeting_rolls_back_before_start_time():
    """Xóa đơn JOIN_MEETING trước start_time gỡ user khỏi buổi sinh hoạt."""
    now = datetime.now(UTC)
    meeting = Meeting(
        id=42,
        title="Buổi sắp diễn ra",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[MeetingParticipant(id=5, user_id=7, meeting_id=42)],
    )

    permission_repo = MagicMock()
    req = PermissionRequest(
        id=88,
        created_by=7,
        note="Tham gia buổi sinh hoạt",
        payload=JoinMeetingPayload(meeting_id=42),
    )
    permission_repo.get_by_id.return_value = req
    permission_repo.delete.return_value = True

    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = meeting

    participant_repo = MagicMock()
    participant_repo.get_by_meeting_and_user.return_value = meeting.participants[0]

    strategy = JoinMeetingStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
    )
    uc = DeletePermissionRequestUseCase(
        repo=permission_repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    assert uc.execute(88) is True
    participant_repo.remove_participant.assert_called_once_with(
        meeting_id=42, user_id=7
    )
    permission_repo.delete.assert_called_once_with(88)


def test_delete_join_meeting_rejects_when_already_checked_in():
    """Không thể hoàn tác khi thành viên đã điểm danh tại buổi sinh hoạt."""
    now = datetime.now(UTC)
    checked_in_participant = MeetingParticipant(
        id=5,
        user_id=7,
        meeting_id=42,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
        check_in_method=CheckInMethod.CARD,
        check_in_at=now - timedelta(minutes=5),
    )
    meeting = Meeting(
        id=42,
        title="Buổi sắp diễn ra",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[checked_in_participant],
    )

    permission_repo = MagicMock()
    req = PermissionRequest(
        id=89,
        created_by=7,
        note="Tham gia buổi sinh hoạt",
        payload=JoinMeetingPayload(meeting_id=42),
    )
    permission_repo.get_by_id.return_value = req

    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = meeting

    participant_repo = MagicMock()
    participant_repo.get_by_meeting_and_user.return_value = checked_in_participant

    strategy = JoinMeetingStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
    )
    uc = DeletePermissionRequestUseCase(
        repo=permission_repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    with pytest.raises(HTTPException) as exc_info:
        uc.execute(89)

    assert exc_info.value.status_code == 400
    assert "đã điểm danh" in exc_info.value.detail
    participant_repo.remove_participant.assert_not_called()
    permission_repo.delete.assert_not_called()


def test_delete_join_meeting_rejects_after_start_time():
    """Không thể hoàn tác khi buổi sinh hoạt đã bắt đầu."""
    now = datetime.now(UTC)
    meeting = Meeting(
        id=42,
        title="Buổi đã bắt đầu",
        start_time=now - timedelta(hours=1),
        end_time=now + timedelta(hours=1),
        participants=[MeetingParticipant(id=5, user_id=7, meeting_id=42)],
    )

    permission_repo = MagicMock()
    req = PermissionRequest(
        id=90,
        created_by=7,
        note="Tham gia buổi sinh hoạt",
        payload=JoinMeetingPayload(meeting_id=42),
    )
    permission_repo.get_by_id.return_value = req

    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = meeting

    participant_repo = MagicMock()
    participant_repo.get_by_meeting_and_user.return_value = meeting.participants[0]

    strategy = JoinMeetingStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
    )
    uc = DeletePermissionRequestUseCase(
        repo=permission_repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    with pytest.raises(HTTPException) as exc_info:
        uc.execute(90)

    assert exc_info.value.status_code == 400
    assert "buổi sinh hoạt đã bắt đầu" in exc_info.value.detail
    participant_repo.remove_participant.assert_not_called()
    permission_repo.delete.assert_not_called()


@pytest.mark.asyncio
async def test_restore_join_meeting_revalidates_and_registers_again():
    """Khôi phục đơn JOIN_MEETING chạy lại validate rồi ghi danh lại thành viên."""
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    now = datetime.now(UTC)
    meeting = Meeting(
        id=42,
        title="Buổi sắp diễn ra",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[],
    )
    meeting_repo.get_by_id.return_value = meeting
    meeting_repo.get_meeting_with_lock.return_value = meeting
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    deleted_req = PermissionRequest(
        id=91,
        created_by=7,
        note="Tham gia buổi sinh hoạt",
        payload=JoinMeetingPayload(meeting_id=42),
        is_deleted=True,
    )
    permission_repo.get_by_id_including_deleted.return_value = deleted_req

    def _restore(req):
        req.is_deleted = False
        return req

    permission_repo.restore.side_effect = _restore

    strategy = JoinMeetingStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )
    uc = RestorePermissionRequestUseCase(
        repo=permission_repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    restored = await uc.execute(91)

    assert restored is not None
    assert restored.is_deleted is False
    permission_repo.restore.assert_called_once()
    participant_repo.add_participant.assert_called_once()
    added_p = participant_repo.add_participant.call_args[0][0]
    assert added_p.user_id == 7
    assert added_p.meeting_id == 42
    assert added_p.role == ParticipantRole.TRAINEE


@pytest.mark.asyncio
async def test_join_meeting_rejects_when_meeting_is_full():
    """Chặn tạo đơn khi buổi sinh hoạt đã hết chỗ ngồi."""
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()

    from app.core.config import settings

    now = datetime.now(UTC)
    full_participants = [
        MeetingParticipant(id=i, user_id=100 + i, meeting_id=44)
        for i in range(settings.MAX_SEATS)
    ]
    full_meeting = Meeting(
        id=44,
        title="Buổi đã hết chỗ",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=full_participants,
    )
    meeting_repo.get_meeting_with_lock.return_value = full_meeting
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.JOIN_MEETING,
            note="Xin vào buổi đã đầy",
            meeting_id=44,
            user_id=7,
        )

    assert exc_info.value.status_code == 400
    assert "hết chỗ ngồi" in exc_info.value.detail
    permission_repo.save.assert_not_called()
    participant_repo.add_participant.assert_not_called()


@pytest.mark.asyncio
async def test_join_meeting_succeeds_when_absence_frees_a_seat():
    """Buổi đủ MAX_SEATS nhưng có đơn ABSENCE hợp lệ thì vẫn còn ghế trống."""
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    from app.core.config import settings

    now = datetime.now(UTC)
    full_participants = [
        MeetingParticipant(id=i, user_id=100 + i, meeting_id=45)
        for i in range(settings.MAX_SEATS)
    ]
    meeting = Meeting(
        id=45,
        title="Buổi đủ người nhưng có 2 đơn vắng",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=full_participants,
    )
    meeting_repo.get_meeting_with_lock.return_value = meeting
    permission_repo.get_absence_user_ids_by_meeting.return_value = {100, 101}

    def _save_req(req):
        req.id = req.id or 1
        return req

    permission_repo.save.side_effect = _save_req

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    result = await use_case.execute(
        category=RequestCategory.JOIN_MEETING,
        note="Vào ghế của người vắng",
        meeting_id=45,
        user_id=7,
    )

    assert result.category == RequestCategory.JOIN_MEETING
    assert result.meeting_id == 45
    participant_repo.add_participant.assert_called_once()
    added_p = participant_repo.add_participant.call_args[0][0]
    assert added_p.user_id == 7
    assert added_p.meeting_id == 45


@pytest.mark.asyncio
async def test_join_meeting_acquires_row_lock():
    """Validate phải lấy buổi sinh hoạt kèm khóa giao dịch (SELECT ... FOR UPDATE)."""
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    meeting = _future_meeting(meeting_id=46)
    meeting_repo.get_meeting_with_lock.return_value = meeting
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    def _save_req(req):
        req.id = req.id or 1
        return req

    permission_repo.save.side_effect = _save_req

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    await use_case.execute(
        category=RequestCategory.JOIN_MEETING,
        note="Kiểm tra khóa hàng",
        meeting_id=46,
        user_id=7,
    )

    meeting_repo.get_meeting_with_lock.assert_called_once_with(46)


def test_upcoming_meetings_with_seats_marks_is_participating():
    """API buổi sinh hoạt sắp tới trả đúng is_participating theo user hiện tại."""
    from app.meeting.application.get_upcoming_meetings_with_seats_use_case import (
        GetUpcomingMeetingsWithSeatsUseCase,
    )

    meeting_repo = MagicMock()
    permission_repo = MagicMock()

    now = datetime.now(UTC)
    m1 = Meeting(
        id=1,
        title="Meeting 1",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[MeetingParticipant(id=1, user_id=11)],
    )
    m2 = Meeting(
        id=2,
        title="Meeting 2",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=[],
    )

    meeting_repo.get_all_with_participants.return_value = [m1, m2]
    meeting_repo.get_upcoming_meetings.return_value = [m1, m2]
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    use_case = GetUpcomingMeetingsWithSeatsUseCase(
        meeting_repo=meeting_repo,
        permission_repo=permission_repo,
    )

    results = use_case.execute(from_date=now, user_id=11)

    assert results[0].is_participating is True
    assert results[1].is_participating is False

    anonymous_results = use_case.execute(from_date=now)
    assert anonymous_results[0].is_participating is False
    assert anonymous_results[1].is_participating is False


@pytest.mark.asyncio
async def test_meeting_participant_joined_notification_handler(monkeypatch):
    """Handler gửi thông báo plain text cho cá nhân và room quản lý."""
    monkeypatch.setattr(
        "app.permission_request.application.event_handlers.settings.DISCORD_PERMISSION_ROOM_ID",
        "123456789",
    )

    from app.shared.infrastructure.notification.channel import (
        ChannelDeliveryResult,
        ChannelType,
    )

    mock_dispatcher = MagicMock()
    mock_dispatcher.dispatch = AsyncMock(return_value={})
    mock_dispatcher.dispatch_room = AsyncMock(
        return_value=ChannelDeliveryResult(
            channel=ChannelType.DISCORD, success=True, status="SENT"
        )
    )

    user_repo = MagicMock()
    user_repo.get_by_id.return_value = User(
        id=7,
        name="Nguyễn Văn A",
        email="test@example.com",
        timezone="Asia/Ho_Chi_Minh",
        zalo_bot_id="zalo_7",
    )

    now = datetime.now(UTC)
    meeting = Meeting(
        id=42,
        title="Sinh hoạt tuần 12",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )
    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = meeting

    duty_repo = MagicMock()
    duty_repo.get_by_meeting_id.return_value = []

    handler = MeetingParticipantJoinedNotificationHandler(
        dispatcher=mock_dispatcher,
        user_repo=user_repo,
        meeting_repo=meeting_repo,
        duty_repo=duty_repo,
    )

    event = MeetingParticipantJoined(
        request_id=1,
        user_id=7,
        meeting_id=42,
        note="Em muốn tham gia thêm",
    )

    await handler.handle(event)
    await asyncio.sleep(0.01)

    assert mock_dispatcher.dispatch.call_count == 1
    assert mock_dispatcher.dispatch_room.call_count == 1

    user_payload = mock_dispatcher.dispatch.call_args.args[0]
    room_payload = mock_dispatcher.dispatch_room.call_args.kwargs["payload"]

    # Thông báo không chứa ký tự markdown thô
    raw_texts = [
        user_payload.title,
        user_payload.content,
        room_payload.title,
        room_payload.content,
    ]
    for field in [*user_payload.fields, *room_payload.fields]:
        raw_texts.append(field["value"])
    for text in raw_texts:
        assert "**" not in text
        assert "`" not in text
        assert "*" not in text


@pytest.mark.asyncio
async def test_meeting_participant_joined_warns_about_lab_duty(monkeypatch):
    """Handler cảnh báo lịch trực nhật phòng Lab khi buổi sinh hoạt có ca trực."""
    monkeypatch.setattr(
        "app.permission_request.application.event_handlers.settings.DISCORD_PERMISSION_ROOM_ID",
        "123456789",
    )

    mock_dispatcher = MagicMock()
    mock_dispatcher.dispatch = AsyncMock(return_value={})
    mock_dispatcher.dispatch_room = AsyncMock(return_value={})

    user_repo = MagicMock()
    user_repo.get_by_id.return_value = User(
        id=7,
        name="Bạn B",
        email="b@example.com",
        timezone="Asia/Ho_Chi_Minh",
    )

    now = datetime.now(UTC)
    meeting = Meeting(
        id=42,
        title="Nhóm 1",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )
    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = meeting

    from app.duty.domain.entity import CleaningDuty, DutyStatus

    duty_repo = MagicMock()
    duty_repo.get_by_meeting_id.return_value = [
        CleaningDuty(
            id=50,
            duty_date=(now + timedelta(days=1)).date(),
            team_id=[1],
            team_name="Nhóm 1 Gen 2",
            meeting_id=42,
            status=DutyStatus.PENDING,
        )
    ]

    handler = MeetingParticipantJoinedNotificationHandler(
        dispatcher=mock_dispatcher,
        user_repo=user_repo,
        meeting_repo=meeting_repo,
        duty_repo=duty_repo,
    )

    await handler.handle(
        MeetingParticipantJoined(
            request_id=2,
            user_id=7,
            meeting_id=42,
            note="Tham gia cùng nhóm",
        )
    )
    await asyncio.sleep(0.01)

    assert mock_dispatcher.dispatch.call_count == 1
    user_payload = mock_dispatcher.dispatch.call_args.args[0]
    field_names = [f["name"] for f in user_payload.fields]
    assert any("Lịch trực nhật phòng Lab" in name for name in field_names)


@pytest.mark.asyncio
async def test_permission_request_notification_labels_join_meeting(monkeypatch):
    """Đơn JOIN_MEETING hiển thị nhãn 'Xin tham gia buổi sinh hoạt' trong thông báo."""
    monkeypatch.setattr(
        "app.permission_request.application.event_handlers.settings.DISCORD_PERMISSION_ROOM_ID",
        "123456789",
    )

    mock_dispatcher = MagicMock()
    mock_dispatcher.dispatch = AsyncMock(return_value={})
    mock_dispatcher.dispatch_room = AsyncMock(return_value={})

    user_repo = MagicMock()
    user_repo.get_by_id.return_value = User(
        id=7,
        name="Nguyễn Văn A",
        email="test@example.com",
        timezone="Asia/Ho_Chi_Minh",
    )

    handler = PermissionRequestNotificationHandler(
        dispatcher=mock_dispatcher,
        user_repo=user_repo,
    )

    event = PermissionRequestCreated(
        request_id=1,
        user_id=7,
        category=RequestCategory.JOIN_MEETING,
        note="Em muốn tham gia thêm",
        start_time=None,
    )
    user = user_repo.get_by_id.return_value

    await handler._send_notification_task(event, user)

    assert mock_dispatcher.dispatch_room.call_count == 1
    payload = mock_dispatcher.dispatch_room.call_args.kwargs["payload"]
    assert "XIN THAM GIA BUỔI SINH HOẠT" in payload.title
    assert "Xin tham gia buổi sinh hoạt" in payload.content


@pytest.mark.asyncio
async def test_join_meeting_keeps_existing_membership_in_other_meeting():
    """Tham gia buổi B không làm thay đổi tư cách thành viên ở buổi A."""
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    meeting_b = _future_meeting(meeting_id=60)
    meeting_repo.get_meeting_with_lock.return_value = meeting_b
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    def _save_req(req):
        req.id = req.id or 1
        return req

    permission_repo.save.side_effect = _save_req

    use_case = _create_join_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    result = await use_case.execute(
        category=RequestCategory.JOIN_MEETING,
        note="Muốn tham gia thêm buổi B",
        meeting_id=60,
        user_id=7,
    )

    assert result.meeting_id == 60
    # Chỉ thêm vào buổi B, tuyệt đối không gỡ khỏi buổi A nào khác.
    participant_repo.remove_participant.assert_not_called()
    participant_repo.add_participant.assert_called_once()
    added_p = participant_repo.add_participant.call_args[0][0]
    assert added_p.meeting_id == 60
    assert added_p.user_id == 7
