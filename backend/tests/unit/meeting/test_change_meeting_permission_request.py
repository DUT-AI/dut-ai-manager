import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

import app.homework.infrastructure.model  # noqa: F401
import app.permission_request.infrastructure.model  # noqa: F401
import app.user.infrastructure.model  # noqa: F401
import app.violation.infrastructure.model  # noqa: F401
from app.core.config import settings
from app.meeting.application.get_upcoming_meetings_with_seats_use_case import (
    GetUpcomingMeetingsWithSeatsUseCase,
)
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
    MeetingParticipantTransferredNotificationHandler,
)
from app.permission_request.application.restore_permission_request_use_case import (
    RestorePermissionRequestUseCase,
)
from app.permission_request.application.strategies import (
    ChangeMeetingStrategy,
    PermissionStrategyRegistry,
)
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.events import (
    MeetingParticipantTransferred,
    PermissionRequestCreated,
)
from app.permission_request.domain.payloads import ChangeMeetingPayload
from app.permission_request.domain.value_objects import RequestCategory
from app.user.domain.entity import UserEntity as User


def _create_change_meeting_uc(
    permission_repo, meeting_repo, participant_repo=None, event_bus=None
):
    bus = event_bus or MagicMock()
    p_repo = participant_repo or MagicMock()
    strategy = ChangeMeetingStrategy(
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


@pytest.mark.asyncio
async def test_change_meeting_success_from_a_to_b():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    now = datetime.now(UTC)
    start_b = now + timedelta(days=2)
    end_b = start_b + timedelta(hours=2)

    # Meeting A cũ (chưa bắt đầu)
    meeting_a = Meeting(
        id=101,
        title="Meeting A (Ca Sáng T7)",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[
            MeetingParticipant(
                id=1,
                user_id=10,
                meeting_id=101,
                role=ParticipantRole.TRAINER,
            )
        ],
    )

    # Meeting B đích
    meeting_b = Meeting(
        id=102,
        title="Meeting B (Ca Chiều CN)",
        start_time=start_b,
        end_time=end_b,
        participants=[MeetingParticipant(id=2, user_id=20, meeting_id=102)],
    )

    meeting_repo.get_meeting_with_lock.return_value = meeting_b
    meeting_repo.get_by_id.return_value = meeting_a
    meeting_repo.get_with_participants.return_value = meeting_a
    participant_repo.get_by_meeting_and_user.return_value = meeting_a.participants[0]
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    def _save_req(req):
        req.id = req.id or 1
        return req

    permission_repo.save.side_effect = _save_req

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    result = await use_case.execute(
        category=RequestCategory.CHANGE_MEETING,
        note="Xin đổi ca do bận lịch thi",
        meeting_id=102,
        old_meeting_id=101,
        user_id=10,
    )

    # 1. Kiểm tra PermissionRequest trả về
    assert result.category == RequestCategory.CHANGE_MEETING
    assert result.created_by == 10
    assert result.meeting_id == 102
    assert result.old_meeting_id == 101

    # 2. Kiểm tra rút khỏi Meeting A qua participant_repo
    participant_repo.remove_participant.assert_called_once_with(
        meeting_id=101, user_id=10
    )

    # 3. Kiểm tra thêm vào Meeting B qua participant_repo (bảo toàn role TRAINER)
    participant_repo.add_participant.assert_called_once()
    added_p = participant_repo.add_participant.call_args[0][0]
    assert added_p.user_id == 10
    assert added_p.meeting_id == 102
    assert added_p.role == ParticipantRole.TRAINER
    assert added_p.attendance_status == AttendanceStatus.NOT_CHECKED_IN
    assert added_p.punctuality_status == PunctualityStatus.PENDING

    # 4. Kiểm tra hủy đơn cũ
    permission_repo.cancel_active_requests_by_meeting.assert_called_once_with(
        user_id=10, meeting_id=101
    )

    # 5. Kiểm tra phát events
    assert event_bus.publish.call_count == 2
    published_types = [
        call[0][0].__class__ for call in event_bus.publish.call_args_list
    ]
    assert MeetingParticipantTransferred in published_types
    assert PermissionRequestCreated in published_types


@pytest.mark.asyncio
async def test_change_meeting_rejects_without_old_meeting():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.CHANGE_MEETING,
            note="Thiếu ca hiện tại",
            meeting_id=102,
            old_meeting_id=None,
            user_id=15,
        )

    assert exc_info.value.status_code == 400
    assert "Vui lòng chọn buổi sinh hoạt hiện tại" in exc_info.value.detail


@pytest.mark.asyncio
async def test_change_meeting_rejects_when_user_not_participant_in_old_meeting():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()

    now = datetime.now(UTC)
    meeting_a = Meeting(
        id=101,
        title="Meeting A",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[MeetingParticipant(id=1, user_id=99, meeting_id=101)],
    )
    meeting_b = Meeting(
        id=102,
        title="Meeting B",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=[],
    )

    meeting_repo.get_by_id.return_value = meeting_a
    meeting_repo.get_meeting_with_lock.return_value = meeting_b

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.CHANGE_MEETING,
            note="Không có mặt trong ca cũ",
            meeting_id=102,
            old_meeting_id=101,
            user_id=15,  # user_id 15 không nằm trong meeting_a
        )

    assert exc_info.value.status_code == 400
    assert "Bạn không có mặt trong danh sách tham gia của buổi sinh hoạt hiện tại đã chọn" in exc_info.value.detail


@pytest.mark.asyncio
async def test_change_meeting_rejects_when_meeting_b_is_full():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    event_bus = MagicMock()

    now = datetime.now(UTC)
    # Meeting B có đủ MAX_SEATS = 35 participants
    participants = [
        MeetingParticipant(id=i, user_id=100 + i, meeting_id=103)
        for i in range(settings.MAX_SEATS)
    ]
    meeting_b = Meeting(
        id=103,
        title="Meeting B Full",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=participants,
    )

    # Meeting A cũ
    meeting_a = Meeting(
        id=999,
        title="Meeting A",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[MeetingParticipant(id=1, user_id=999, meeting_id=999)],
    )
    meeting_repo.get_by_id.return_value = meeting_a
    meeting_repo.get_meeting_with_lock.return_value = meeting_b
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.CHANGE_MEETING,
            note="Xin vào ca",
            meeting_id=103,
            old_meeting_id=999,
            user_id=999,
        )

    assert exc_info.value.status_code == 400
    assert "hết chỗ ngồi" in exc_info.value.detail


@pytest.mark.asyncio
async def test_change_meeting_considers_absence_requests_as_available_seats():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()
    event_bus.publish = AsyncMock()

    now = datetime.now(UTC)
    # Meeting B có đủ 35 participants nhưng có 2 người nộp đơn ABSENCE
    participants = [
        MeetingParticipant(id=i, user_id=100 + i, meeting_id=104)
        for i in range(settings.MAX_SEATS)
    ]
    meeting_b = Meeting(
        id=104,
        title="Meeting B with 2 Absences",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=participants,
    )

    meeting_a = Meeting(
        id=888,
        title="Meeting A",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[MeetingParticipant(id=1, user_id=888, meeting_id=888)],
    )
    meeting_repo.get_by_id.return_value = meeting_a
    meeting_repo.get_meeting_with_lock.return_value = meeting_b
    participant_repo.get_by_meeting_and_user.return_value = meeting_a.participants[0]
    # User 100 và 101 có đơn ABSENCE
    permission_repo.get_absence_user_ids_by_meeting.return_value = {100, 101}

    def _save_req_abs(req):
        req.id = req.id or 1
        return req

    permission_repo.save.side_effect = _save_req_abs

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    # Đổi thành công vì ghế khả dụng = 35 - (35 - 2) = 2 > 0
    result = await use_case.execute(
        category=RequestCategory.CHANGE_MEETING,
        note="Đổi vào ghế của người vắng",
        meeting_id=104,
        old_meeting_id=888,
        user_id=888,
    )

    assert result.category == RequestCategory.CHANGE_MEETING
    participant_repo.add_participant.assert_called_once()
    added_p = participant_repo.add_participant.call_args[0][0]
    assert added_p.user_id == 888
    assert added_p.meeting_id == 104


@pytest.mark.asyncio
async def test_change_meeting_rejects_when_meeting_b_in_past():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    event_bus = MagicMock()

    now = datetime.now(UTC)
    meeting_b = Meeting(
        id=105,
        title="Meeting B in Past",
        start_time=now - timedelta(hours=1),
        end_time=now + timedelta(hours=1),
        participants=[],
    )

    meeting_a = Meeting(
        id=10,
        title="Meeting A",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[MeetingParticipant(id=1, user_id=10, meeting_id=10)],
    )
    meeting_repo.get_by_id.return_value = meeting_a
    meeting_repo.get_meeting_with_lock.return_value = meeting_b

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.CHANGE_MEETING,
            note="Xin vào ca đã bắt đầu",
            meeting_id=105,
            old_meeting_id=10,
            user_id=10,
        )

    assert exc_info.value.status_code == 400
    assert "đã bắt đầu hoặc đã kết thúc" in exc_info.value.detail


@pytest.mark.asyncio
async def test_change_meeting_rejects_same_meeting_id():
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    event_bus = MagicMock()

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        event_bus=event_bus,
    )

    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.CHANGE_MEETING,
            note="Đổi sang chính nó",
            meeting_id=100,
            old_meeting_id=100,
            user_id=10,
        )

    assert exc_info.value.status_code == 400
    assert "Không thể đổi sang cùng một buổi họp" in exc_info.value.detail


def test_get_upcoming_meetings_with_seats():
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

    results = use_case.execute(from_date=now)

    assert len(results) == 2
    assert results[0].id == 1
    assert results[0].occupied_seats == 1
    assert results[0].available_seats == settings.MAX_SEATS - 1
    assert results[0].is_full is False

    assert results[1].id == 2
    assert results[1].occupied_seats == 0
    assert results[1].available_seats == settings.MAX_SEATS
    assert results[1].is_full is False


@pytest.mark.asyncio
async def test_meeting_participant_transferred_notification_handler(monkeypatch):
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
    user = User(
        id=10,
        name="Nguyễn Văn A",
        email="test@example.com",
        timezone="Asia/Ho_Chi_Minh",
        discord_id="discord_123",
        zalo_bot_id="zalo_123",
    )
    user_repo.get_by_id.return_value = user

    meeting_repo = MagicMock()
    now = datetime.now(UTC)
    m_old = Meeting(
        id=101, title="Ca Cũ", start_time=now, end_time=now + timedelta(hours=2)
    )
    m_new = Meeting(
        id=102,
        title="Ca Mới",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )
    meeting_repo.get_by_id.side_effect = lambda mid: m_old if mid == 101 else m_new

    handler = MeetingParticipantTransferredNotificationHandler(
        dispatcher=mock_dispatcher,
        user_repo=user_repo,
        meeting_repo=meeting_repo,
    )

    event = MeetingParticipantTransferred(
        request_id=1,
        user_id=10,
        old_meeting_id=101,
        new_meeting_id=102,
        note="Bận việc",
    )

    await handler.handle(event)
    await asyncio.sleep(0.01)  # Chờ create_task chạy

    assert mock_dispatcher.dispatch.call_count == 1
    assert mock_dispatcher.dispatch_room.call_count == 1


@pytest.mark.asyncio
async def test_meeting_participant_transferred_notifies_duty_schedule(monkeypatch):
    """
    Kiểm tra khi học viên đổi sang meeting ĐÃ CÓ ca trực nhật:
    - Nhận tin xác nhận đổi ca (có field trực nhật)
    - Nhận thêm tin phân công trực nhật phòng Lab
    """
    monkeypatch.setattr(
        "app.permission_request.application.event_handlers.settings.DISCORD_PERMISSION_ROOM_ID",
        "123456789",
    )
    mock_dispatcher = AsyncMock()

    user_repo = MagicMock()
    user = User(
        id=10,
        name="Bạn A",
        email="a@example.com",
        timezone="Asia/Ho_Chi_Minh",
    )
    user_repo.get_by_id.return_value = user

    meeting_repo = MagicMock()
    now = datetime.now(UTC)
    m_old = Meeting(
        id=101,
        title="Nhóm 2",
        start_time=now,
        end_time=now + timedelta(hours=2),
    )
    m_new = Meeting(
        id=102,
        title="Nhóm 1",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )
    meeting_repo.get_by_id.side_effect = lambda mid: m_old if mid == 101 else m_new

    duty_repo = MagicMock()
    from app.duty.domain.entity import CleaningDuty, DutyStatus

    duty_repo.get_by_meeting_id.return_value = [
        CleaningDuty(
            id=50,
            duty_date=(now + timedelta(days=1)).date(),
            team_id=[1],
            team_name="Nhóm 1 Gen 2",
            meeting_id=102,
            status=DutyStatus.PENDING,
        )
    ]

    handler = MeetingParticipantTransferredNotificationHandler(
        dispatcher=mock_dispatcher,
        user_repo=user_repo,
        meeting_repo=meeting_repo,
        duty_repo=duty_repo,
    )

    event = MeetingParticipantTransferred(
        request_id=1,
        user_id=10,
        old_meeting_id=101,
        new_meeting_id=102,
        note="Đổi sang học cùng nhóm 1",
    )

    await handler.handle(event)
    await asyncio.sleep(0.01)

    # Dispatch: 1 xác nhận đổi ca + 1 thông báo phân công trực nhật = 2
    assert mock_dispatcher.dispatch.call_count == 2
    titles = [call.args[0].title for call in mock_dispatcher.dispatch.call_args_list]
    assert any("XÁC NHẬN ĐỔI CA" in t for t in titles)
    assert any("PHÂN CÔNG TRỰC NHẬT" in t for t in titles)
    # Room dispatch: 1
    assert mock_dispatcher.dispatch_room.call_count == 1


@pytest.mark.asyncio
async def test_change_meeting_rejects_when_old_meeting_started_or_checked_in():
    """Chặn đổi ca nếu buổi cũ đã bắt đầu hoặc user đã check-in tại buổi cũ."""
    permission_repo = MagicMock()
    meeting_repo = MagicMock()
    participant_repo = MagicMock()
    event_bus = MagicMock()

    now = datetime.now(UTC)
    meeting_b = Meeting(
        id=102,
        title="Meeting B",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=[],
    )
    meeting_repo.get_meeting_with_lock.return_value = meeting_b

    use_case = _create_change_meeting_uc(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=participant_repo,
        event_bus=event_bus,
    )

    # 1. Buổi cũ đã bắt đầu
    meeting_a_started = Meeting(
        id=101,
        title="Meeting A Started",
        start_time=now - timedelta(minutes=10),
        end_time=now + timedelta(hours=1),
        participants=[MeetingParticipant(id=1, user_id=10, meeting_id=101)],
    )
    meeting_repo.get_by_id.return_value = meeting_a_started
    with pytest.raises(HTTPException) as exc_info:
        await use_case.execute(
            category=RequestCategory.CHANGE_MEETING,
            note="Đổi muộn",
            meeting_id=102,
            old_meeting_id=101,
            user_id=10,
        )
    assert exc_info.value.status_code == 400
    assert "buổi sinh hoạt đã bắt đầu" in exc_info.value.detail

    # 2. Buổi cũ chưa bắt đầu nhưng user đã check-in sớm
    meeting_a_checked_in = Meeting(
        id=101,
        title="Meeting A Checked-in",
        start_time=now + timedelta(minutes=15),
        end_time=now + timedelta(hours=2),
        participants=[
            MeetingParticipant(
                id=1,
                user_id=10,
                meeting_id=101,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
                check_in_method=CheckInMethod.CARD,
                check_in_at=now - timedelta(minutes=1),
            )
        ],
    )
    meeting_repo.get_by_id.return_value = meeting_a_checked_in
    with pytest.raises(HTTPException) as exc_info2:
        await use_case.execute(
            category=RequestCategory.CHANGE_MEETING,
            note="Đã check-in rồi đòi đổi",
            meeting_id=102,
            old_meeting_id=101,
            user_id=10,
        )
    assert exc_info2.value.status_code == 400
    assert "đã điểm danh" in exc_info2.value.detail


def test_delete_change_meeting_rolls_back_before_start_time():
    """Xóa đơn CHANGE_MEETING trước start_time hoàn tác user về buổi cũ và giữ nguyên role."""
    now = datetime.now(UTC)
    old_meeting = Meeting(
        id=101,
        title="Meeting A",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[],
    )
    new_participant = MeetingParticipant(
        id=5,
        user_id=10,
        meeting_id=102,
        role=ParticipantRole.TRAINER,
    )
    new_meeting = Meeting(
        id=102,
        title="Meeting B",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=[new_participant],
    )

    permission_repo = MagicMock()
    req = PermissionRequest(
        id=88,
        created_by=10,
        note="Đổi ca",
        payload=ChangeMeetingPayload(meeting_id=102, old_meeting_id=101),
    )
    permission_repo.get_by_id.return_value = req
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()
    permission_repo.delete.return_value = True

    meeting_repo = MagicMock()
    meeting_repo.get_meeting_with_lock.return_value = old_meeting
    meeting_repo.get_by_id.return_value = new_meeting

    participant_repo = MagicMock()
    participant_repo.get_by_meeting_and_user.return_value = new_participant

    strategy = ChangeMeetingStrategy(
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
        meeting_id=102, user_id=10
    )
    participant_repo.add_participant.assert_called_once()
    restored_p = participant_repo.add_participant.call_args[0][0]
    assert restored_p.meeting_id == 101
    assert restored_p.user_id == 10
    assert restored_p.role == ParticipantRole.TRAINER
    assert restored_p.attendance_status == AttendanceStatus.NOT_CHECKED_IN


def test_delete_change_meeting_rejects_after_start_time():
    """Xóa đơn CHANGE_MEETING sau giờ bắt đầu bị từ chối với HTTP 400."""
    now = datetime.now(UTC)
    old_meeting = Meeting(
        id=101,
        title="Meeting A",
        start_time=now - timedelta(hours=1),
        end_time=now + timedelta(hours=1),
        participants=[],
    )
    new_meeting = Meeting(
        id=102,
        title="Meeting B",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=[MeetingParticipant(user_id=10, meeting_id=102)],
    )

    permission_repo = MagicMock()
    req = PermissionRequest(
        id=89,
        created_by=10,
        note="Đổi ca",
        payload=ChangeMeetingPayload(meeting_id=102, old_meeting_id=101),
    )
    permission_repo.get_by_id.return_value = req
    meeting_repo = MagicMock()
    meeting_repo.get_meeting_with_lock.return_value = old_meeting
    meeting_repo.get_by_id.return_value = new_meeting
    participant_repo = MagicMock()
    participant_repo.get_by_meeting_and_user.return_value = new_meeting.participants[0]

    strategy = ChangeMeetingStrategy(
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
    permission_repo.delete.assert_not_called()


@pytest.mark.asyncio
async def test_restore_change_meeting_checks_seats():
    """Khôi phục đơn CHANGE_MEETING kiểm tra lại số chỗ trống ở buổi đích."""
    now = datetime.now(UTC)
    old_meeting = Meeting(
        id=101,
        title="Meeting A",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
        participants=[MeetingParticipant(user_id=10, meeting_id=101)],
    )
    full_participants = [
        MeetingParticipant(id=i, user_id=200 + i, meeting_id=102)
        for i in range(settings.MAX_SEATS)
    ]
    new_meeting_full = Meeting(
        id=102,
        title="Meeting B Full",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        participants=full_participants,
    )

    deleted_req = PermissionRequest(
        id=90,
        created_by=10,
        note="Đổi ca",
        payload=ChangeMeetingPayload(meeting_id=102, old_meeting_id=101),
        is_deleted=True,
    )
    permission_repo = MagicMock()
    permission_repo.get_by_id_including_deleted.return_value = deleted_req
    permission_repo.get_absence_user_ids_by_meeting.return_value = set()

    meeting_repo = MagicMock()
    meeting_repo.get_by_id.return_value = old_meeting
    meeting_repo.get_meeting_with_lock.return_value = new_meeting_full

    strategy = ChangeMeetingStrategy(
        permission_repo=permission_repo,
        meeting_repo=meeting_repo,
        participant_repo=MagicMock(),
    )
    uc = RestorePermissionRequestUseCase(
        repo=permission_repo,
        strategy_registry=PermissionStrategyRegistry([strategy]),
    )

    with pytest.raises(HTTPException) as exc_info:
        await uc.execute(90)
    assert exc_info.value.status_code == 400
    assert "hết chỗ ngồi" in exc_info.value.detail
    permission_repo.restore.assert_not_called()
