"""
Unit tests for the modern Duty CQRS handlers (commands + queries) and the
duty outbox notification handlers.

Modernization notes (legacy use cases were removed from production):
- ``ToggleDutyScheduleUseCase`` -> ``ToggleDutyScheduleCommandHandler``
- ``SubmitDutyEvidenceUseCase`` -> ``SubmitDutyEvidenceCommandHandler``
- ``ApproveDutyUseCase``/``RejectDutyUseCase`` -> ``ApproveDutyCommandHandler``
  / ``RejectDutyCommandHandler``
- ``UpdateDutyUseCase`` -> ``UpdateDutyCommandHandler`` (``UpdateDutyRequest``
  -> ``DutyUpdate``)
- ``BatchCreateDutyUseCase`` -> ``CreateDutyCommandHandler`` with several
  ``team_ids`` (``BatchCreateDutyRequest``)
- ``DeleteDutyUseCase``/``RestoreDutyUseCase`` -> ``DeleteDutyCommandHandler``
  / ``RestoreDutyCommandHandler``
- ``CheckOverdueDutiesUseCase`` -> ``CheckOverdueDutiesCommandHandler``
- ``GetDutiesUseCase.get_weekly_schedule`` no longer exists; notification
  fan-out moved to outbox event handlers
  (``OnDutyScheduledNotificationHandler``,
  ``OnMeetingScheduleUpdatedDutyHandler``). Event publication is asserted
  through ``FakeAsyncUnitOfWork`` instead of ``mock_event_bus.publish``.
"""

from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.core.principal import AuthPrincipal, PrincipalType
from app.duty.application.commands import (
    ApproveDutyCommandHandler,
    CheckOverdueDutiesCommandHandler,
    CreateDutyCommandHandler,
    DeleteDutyCommandHandler,
    RejectDutyCommandHandler,
    RestoreDutyCommandHandler,
    SubmitDutyEvidenceCommandHandler,
    ToggleDutyScheduleCommandHandler,
    UpdateDutyCommandHandler,
)
from app.duty.application.dtos import (
    DutyCreate,
    DutyUpdate,
    EvidenceUpload,
    SubmitDutyEvidenceCommand,
    ToggleDutyScheduleRequest,
)
from app.duty.application.event_handlers.on_duty_scheduled import (
    OnDutyScheduledNotificationHandler,
)
from app.duty.application.event_handlers.on_meeting_schedule_updated import (
    OnMeetingScheduleUpdatedDutyHandler,
)
from app.duty.contracts import (
    DutyEvidenceSubmittedEvent,
    DutyOverdueDetectedEvent,
    DutyScheduledEvent,
)
from app.duty.domain.constants import DUTY_VIOLATION_CHECK_DELAY_DAYS
from app.duty.domain.entity import CleaningDuty, DutyChecklistItem, DutyStatus
from app.meeting.contracts import (
    MeetingScheduleUpdatedEvent,
    MeetingSummaryDto,
    ParticipantEnrollmentDto,
)
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    InvalidStateTransitionError,
    ValidationDomainError,
)
from app.shared.domain.outbox import OutboxEventRecord, OutboxStatus
from app.team.contracts import TeamSummaryDto
from app.user.contracts import UserContactDto, UserSummaryDto
from tests.fixtures.async_uow import FakeAsyncUnitOfWork

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


@pytest.fixture
def uow() -> FakeAsyncUnitOfWork:
    """Fresh in-memory transaction boundary for each test."""
    return FakeAsyncUnitOfWork()


# --------------------------------------------------------------------------
# Test doubles for the async ports
# --------------------------------------------------------------------------


def _user(uid: int, name: str | None = None) -> UserSummaryDto:
    return UserSummaryDto(
        id=uid,
        name=name or f"User {uid}",
        email=f"user{uid}@dut.vn",
        avatar_url=None,
        timezone="Asia/Ho_Chi_Minh",
        is_active=True,
    )


def _team(
    team_id: int = 12,
    member_ids: tuple[int, ...] = (101, 102, 103),
    team_name: str = "Gen 2 - thứ 3 - 17h30 - 19h30",
) -> TeamSummaryDto:
    return TeamSummaryDto(
        id=team_id,
        team_name=team_name,
        leader_id=None,
        member_ids=member_ids,
    )


def _teams_query(*teams: TeamSummaryDto) -> MagicMock:
    mapping = {team.id: team for team in teams}
    query = MagicMock()
    query.get_team = AsyncMock(side_effect=lambda team_id: mapping.get(team_id))
    query.get_teams_by_ids = AsyncMock(
        side_effect=lambda team_ids: {
            team_id: mapping[team_id] for team_id in team_ids if team_id in mapping
        }
    )
    query.get_user_team_ids = AsyncMock(return_value=[])
    return query


def _users_query(*users: UserSummaryDto) -> MagicMock:
    mapping = {user.id: user for user in users}
    query = MagicMock()
    query.get_summary = AsyncMock(side_effect=lambda uid: mapping.get(uid))
    query.get_summaries_by_ids = AsyncMock(
        side_effect=lambda user_ids: {
            uid: mapping[uid] for uid in user_ids if uid in mapping
        }
    )
    query.get_contact = AsyncMock(
        side_effect=lambda uid: (
            UserContactDto(
                id=uid,
                name=mapping[uid].name,
                email=mapping[uid].email,
                discord_id=None,
                zalo_id=None,
                timezone="Asia/Ho_Chi_Minh",
                is_active=True,
            )
            if uid in mapping
            else None
        )
    )
    return query


def _meeting_summary(
    meeting_id: int = 100,
    title: str = "Buổi học AI",
    start_time: datetime = datetime(2026, 10, 19, 10, 30, tzinfo=UTC),
    end_time: datetime = datetime(2026, 10, 19, 12, 30, tzinfo=UTC),
) -> MeetingSummaryDto:
    return MeetingSummaryDto(
        id=meeting_id,
        title=title,
        start_time=start_time,
        end_time=end_time,
        max_seats=30,
        available_seats=10,
        require_check_in=True,
    )


def _meetings_query(
    summary: MeetingSummaryDto | None = None,
    enrollment: ParticipantEnrollmentDto | None = None,
) -> MagicMock:
    query = MagicMock()
    query.get_meeting_summary = AsyncMock(return_value=summary)
    query.get_participant_enrollment = AsyncMock(return_value=enrollment)
    return query


def _duty_repo(saved_id: int = 101) -> MagicMock:
    repo = MagicMock()

    def _add(duty: CleaningDuty) -> CleaningDuty:
        duty.assign_id(saved_id)
        return duty

    repo.add = AsyncMock(side_effect=_add)
    repo.update = AsyncMock(side_effect=lambda duty: duty)
    repo.delete = AsyncMock(return_value=True)
    repo.get_by_id = AsyncMock(return_value=None)
    repo.get_by_meeting_id = AsyncMock(return_value=[])
    repo.get_by_date_and_team = AsyncMock(return_value=None)
    repo.list_pending_overdue = AsyncMock(return_value=[])
    return repo


def _admin_actor(admin_id: int = 999) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=admin_id,
        actor_type=PrincipalType.USER,
        name="Admin",
        is_superuser=True,
    )


def _trainee_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"Trainee {user_id}",
    )


def _outbox_record(
    event: object,
    event_type: str,
    aggregate_id: str,
    aggregate_type: str = "meeting",
) -> OutboxEventRecord:
    now = datetime.now(UTC)
    return OutboxEventRecord(
        id=uuid4(),
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=event.model_dump(mode="json"),  # type: ignore[attr-defined]
        status=OutboxStatus.PENDING,
        retry_count=0,
        max_retries=5,
        available_at=now,
        processed_at=None,
        created_at=now,
    )


# --------------------------------------------------------------------------
# ToggleDutyScheduleCommandHandler
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_toggle_duty_schedule_enable(uow):
    """Test bật lịch trực nhật cho nhóm Gen 2 khi có meeting."""
    repo = _duty_repo()
    handler = ToggleDutyScheduleCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(_meeting_summary(100)),
    )

    result = await handler.execute(
        ToggleDutyScheduleRequest(
            duty_date=date(2026, 10, 20),
            team_ids=[12],
            enabled=True,
            meeting_id=100,
        )
    )

    assert result is not None
    assert result.id == 101
    assert result.team_ids == [12]
    assert result.meeting_id == 100
    assert result.meeting_title == "Buổi học AI"
    assert result.status == DutyStatus.PENDING.value
    repo.add.assert_awaited_once()
    assert uow.commits == 1
    assert len(uow.events_of(DutyScheduledEvent)) == 1


@pytest.mark.asyncio
async def test_toggle_duty_schedule_enable_without_meeting(uow):
    """Test bật ca trực tự do thành công ngay cả khi không có lịch meeting."""
    repo = _duty_repo()
    meeting_query = _meetings_query()
    handler = ToggleDutyScheduleCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=meeting_query,
    )

    result = await handler.execute(
        ToggleDutyScheduleRequest(
            duty_date=date(2026, 10, 20),
            team_ids=[12],
            enabled=True,
        )
    )

    assert result is not None
    assert result.team_ids == [12]
    assert result.meeting_id is None
    assert result.status == DutyStatus.PENDING.value
    meeting_query.get_meeting_summary.assert_not_awaited()
    repo.add.assert_awaited_once()


@pytest.mark.asyncio
async def test_toggle_duty_schedule_disable(uow):
    """Test tắt ca trực nhật theo Meeting: chuyển sang CANCELLED để giữ lại trên giao diện Lịch Tuần với Switch OFF."""
    existing = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        meeting_id=100,
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.get_by_date_and_team.return_value = existing
    handler = ToggleDutyScheduleCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        ToggleDutyScheduleRequest(
            duty_date=date(2026, 10, 20),
            team_ids=[12],
            enabled=False,
        )
    )

    assert result is None
    assert existing.status == DutyStatus.CANCELLED
    repo.update.assert_awaited_once_with(existing)
    repo.delete.assert_not_called()


@pytest.mark.asyncio
async def test_toggle_duty_schedule_disable_free_duty(uow):
    """Test tắt ca trực tự do: chuyển sang CANCELLED chứ không xóa khỏi hệ thống."""
    existing = CleaningDuty(
        id=2,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        meeting_id=None,
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.get_by_date_and_team.return_value = existing
    handler = ToggleDutyScheduleCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        ToggleDutyScheduleRequest(
            duty_date=date(2026, 10, 20),
            team_ids=[12],
            enabled=False,
        )
    )

    assert result is None
    assert existing.status == DutyStatus.CANCELLED
    repo.update.assert_awaited_once_with(existing)
    repo.delete.assert_not_called()


@pytest.mark.asyncio
async def test_toggle_duty_schedule_disable_completed_raises_error(uow):
    """Không cho phép tắt Switch hủy ca trực khi đã COMPLETED."""
    existing = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.COMPLETED,
    )
    repo = _duty_repo()
    repo.get_by_date_and_team.return_value = existing
    handler = ToggleDutyScheduleCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    with pytest.raises(InvalidStateTransitionError) as exc_info:
        await handler.execute(
            ToggleDutyScheduleRequest(
                duty_date=date(2026, 10, 20),
                team_ids=[12],
                enabled=False,
            )
        )

    assert "đã hoàn thành nghiệm thu" in exc_info.value.message
    repo.update.assert_not_awaited()
    repo.delete.assert_not_called()
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_toggle_duty_schedule_disable_awaiting_approval_raises_error(uow):
    """Không cho phép tắt Switch hủy ca trực khi đang AWAITING_APPROVAL."""
    existing = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.AWAITING_APPROVAL,
    )
    repo = _duty_repo()
    repo.get_by_date_and_team.return_value = existing
    handler = ToggleDutyScheduleCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    with pytest.raises(InvalidStateTransitionError) as exc_info:
        await handler.execute(
            ToggleDutyScheduleRequest(
                duty_date=date(2026, 10, 20),
                team_ids=[12],
                enabled=False,
            )
        )

    assert "đang chờ Admin/HR duyệt" in exc_info.value.message
    repo.update.assert_not_awaited()
    repo.delete.assert_not_called()
    assert uow.commits == 0


# --------------------------------------------------------------------------
# SubmitDutyEvidenceCommandHandler
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_submit_duty_evidence_success(uow):
    """Test 1 người đại diện nộp ảnh và checklist >= 1 -> AWAITING_APPROVAL."""
    duty = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    storage = MagicMock()
    storage.upload_file = AsyncMock(return_value="https://minio.dut.vn/duty-proof.jpg")
    handler = SubmitDutyEvidenceCommandHandler(
        duty_repo=repo,
        storage=storage,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(_user(101, "Trần Thị Tuyết Trinh")),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        duty_id=1,
        command=SubmitDutyEvidenceCommand(
            evidence=[
                EvidenceUpload(
                    filename="clean_lab.jpg",
                    content=b"fake-image-bytes",
                    content_type="image/jpeg",
                )
            ],
            checklist=[
                DutyChecklistItem(id="floor", title="Lau sàn", checked=True),
                DutyChecklistItem(id="tables", title="Lau bàn", checked=True),
            ],
            note="Đã quét sàn và lau bàn",
        ),
        actor=_admin_actor(101),
    )

    assert result.status == DutyStatus.AWAITING_APPROVAL.value
    assert any(item.title == "Lau sàn" and item.checked for item in result.checklist)
    assert result.note == "Đã quét sàn và lau bàn"
    assert len(result.evidence_image_urls) == 1
    assert result.submitted_by_name == "Trần Thị Tuyết Trinh"
    storage.upload_file.assert_awaited_once()
    assert storage.upload_file.await_args.kwargs["object_name"].startswith("duties/1/")
    repo.update.assert_awaited_once_with(duty)
    submitted = uow.events_of(DutyEvidenceSubmittedEvent)
    assert len(submitted) == 1
    assert submitted[0].submitted_by == 101


@pytest.mark.asyncio
async def test_submit_duty_evidence_allows_transferred_in_student(uow):
    """
    Kiểm tra: Bạn A thuộc Nhóm 2 nhưng chuyển ca sinh hoạt sang Nhóm 1.
    Khi nộp minh chứng ca trực nhật gắn với buổi họp của Nhóm 1:
    Bạn A ĐƯỢC PHÉP nộp minh chứng thành công vì có tên trong danh sách
    tham gia buổi họp đó (ParticipantEnrollmentDto từ MeetingQueryPort).
    """
    duty = CleaningDuty(
        id=99,
        duty_date=date.today() + timedelta(days=1),
        team_ids=[11],
        meeting_id=700,
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo(saved_id=99)
    repo.get_by_id.return_value = duty
    enrollment = ParticipantEnrollmentDto(
        meeting_id=700,
        user_id=105,
        role="TRAINEE",
        attendance_status="NOT_CHECKED_IN",
        punctuality_status="PENDING",
        has_excused_absence=False,
        excused_late_until=None,
    )
    meeting_query = _meetings_query(enrollment=enrollment)
    storage = MagicMock()
    storage.upload_file = AsyncMock(return_value="https://minio.dut.vn/evidence.jpg")
    handler = SubmitDutyEvidenceCommandHandler(
        duty_repo=repo,
        storage=storage,
        uow=uow,
        team_query=_teams_query(_team(11, member_ids=(201, 202))),
        user_query=_users_query(_user(105, "Bạn A")),
        meeting_query=meeting_query,
    )

    result = await handler.execute(
        duty_id=99,
        command=SubmitDutyEvidenceCommand(
            evidence=[
                EvidenceUpload(
                    filename="evidence.jpg",
                    content=b"image_bytes",
                    content_type="image/jpeg",
                )
            ],
            checklist=[DutyChecklistItem(id="floor", title="Quét sàn", checked=True)],
            note="Bạn A nhóm 2 học bù nộp thay",
        ),
        actor=_trainee_actor(105),
    )

    assert result.status == DutyStatus.AWAITING_APPROVAL.value
    meeting_query.get_participant_enrollment.assert_awaited_once_with(700, 105)
    repo.update.assert_awaited_once_with(duty)
    submitted = uow.events_of(DutyEvidenceSubmittedEvent)
    assert len(submitted) == 1
    assert submitted[0].submitted_by == 105


@pytest.mark.asyncio
async def test_submit_duty_evidence_rejects_outsider_without_enrollment(uow):
    """Học viên không thuộc nhóm trực và không có enrollment trong buổi họp gắn với ca trực -> ForbiddenError (403)."""
    duty = CleaningDuty(
        id=99,
        duty_date=date.today() + timedelta(days=1),
        team_ids=[11],
        meeting_id=700,
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo(saved_id=99)
    repo.get_by_id.return_value = duty
    storage = MagicMock()
    storage.upload_file = AsyncMock()
    handler = SubmitDutyEvidenceCommandHandler(
        duty_repo=repo,
        storage=storage,
        uow=uow,
        team_query=_teams_query(_team(11, member_ids=(201, 202))),
        user_query=_users_query(),
        meeting_query=_meetings_query(enrollment=None),
    )

    for uid in (105, 106):
        with pytest.raises(ForbiddenError) as exc_info:
            await handler.execute(
                duty_id=99,
                command=SubmitDutyEvidenceCommand(
                    evidence=[
                        EvidenceUpload(
                            filename="evidence.jpg",
                            content=b"image_bytes",
                        )
                    ],
                    checklist=[
                        DutyChecklistItem(id="floor", title="Quét sàn", checked=True)
                    ],
                ),
                actor=_trainee_actor(uid),
            )
        assert "không thuộc nhóm trực nhật" in exc_info.value.message

    storage.upload_file.assert_not_awaited()
    repo.update.assert_not_awaited()
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_submit_duty_evidence_validation_no_images(uow):
    """Nộp minh chứng mà không gửi ảnh nào -> ValidationDomainError."""
    duty = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.PENDING,
        evidence_image_urls=[],
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    storage = MagicMock()
    storage.upload_file = AsyncMock()
    handler = SubmitDutyEvidenceCommandHandler(
        duty_repo=repo,
        storage=storage,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    with pytest.raises(ValidationDomainError) as exc_info:
        await handler.execute(
            duty_id=1,
            command=SubmitDutyEvidenceCommand(
                evidence=[],
                checklist=[
                    DutyChecklistItem(id="floor", title="Lau sàn", checked=True)
                ],
            ),
            actor=_admin_actor(),
        )

    assert "tải lên ít nhất 1 ảnh" in exc_info.value.message
    storage.upload_file.assert_not_awaited()
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_submit_duty_evidence_validation_no_checklist(uow):
    """Nộp minh chứng mà không tích chọn bất kỳ hạng mục nào -> ValidationDomainError."""
    duty = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.PENDING,
        evidence_image_urls=[],
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    storage = MagicMock()
    storage.upload_file = AsyncMock()
    handler = SubmitDutyEvidenceCommandHandler(
        duty_repo=repo,
        storage=storage,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    with pytest.raises(ValidationDomainError) as exc_info:
        await handler.execute(
            duty_id=1,
            command=SubmitDutyEvidenceCommand(
                evidence=[EvidenceUpload(filename="clean.jpg", content=b"image_bytes")],
                checklist=[
                    DutyChecklistItem(id="floor", title="Lau sàn", checked=False)
                ],
            ),
            actor=_admin_actor(),
        )

    assert "tích chọn ít nhất 1 đầu việc" in exc_info.value.message
    storage.upload_file.assert_not_awaited()
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_submit_duty_evidence_not_found(uow):
    """Nộp minh chứng cho ca trực không tồn tại -> EntityNotFoundError."""
    repo = _duty_repo()
    handler = SubmitDutyEvidenceCommandHandler(
        duty_repo=repo,
        storage=MagicMock(),
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    with pytest.raises(EntityNotFoundError) as exc_info:
        await handler.execute(
            duty_id=9999,
            command=SubmitDutyEvidenceCommand(
                evidence=[EvidenceUpload(filename="clean.jpg", content=b"image_bytes")],
                checklist=[
                    DutyChecklistItem(id="floor", title="Lau sàn", checked=True)
                ],
            ),
            actor=_admin_actor(),
        )

    assert exc_info.value.details == {"duty_id": 9999}
    repo.update.assert_not_awaited()


# --------------------------------------------------------------------------
# Approve / Reject
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_approve_duty_by_admin(uow):
    """Test Admin/HR duyệt ca trực -> Chuyển thành COMPLETED."""
    duty = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.AWAITING_APPROVAL,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = ApproveDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(duty_id=1, actor=_admin_actor(999))

    assert result.status == DutyStatus.COMPLETED.value
    assert result.approved_by == 999
    assert result.approved_at is not None
    repo.update.assert_awaited_once_with(duty)
    assert uow.commits == 1


@pytest.mark.asyncio
async def test_reject_duty_by_admin(uow):
    """Test Admin/HR từ chối ca trực -> Chuyển thành REJECTED kèm lý do."""
    duty = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.AWAITING_APPROVAL,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = RejectDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        duty_id=1,
        reason="Sàn còn bẩn, chưa lau bàn",
        actor=_admin_actor(999),
    )

    assert result.status == DutyStatus.REJECTED.value
    assert result.rejection_reason == "Sàn còn bẩn, chưa lau bàn"
    assert result.rejected_by == 999
    repo.update.assert_awaited_once_with(duty)
    assert uow.commits == 1


# --------------------------------------------------------------------------
# Delete / Restore
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delete_duty_completed_raises_error(uow):
    """Không cho phép xóa ca trực khi đã COMPLETED."""
    duty = CleaningDuty(
        id=10,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.COMPLETED,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = DeleteDutyCommandHandler(duty_repo=repo, uow=uow)

    with pytest.raises(InvalidStateTransitionError) as exc_info:
        await handler.execute(duty_id=10)

    assert "đã hoàn thành nghiệm thu" in exc_info.value.message
    repo.update.assert_not_awaited()
    repo.delete.assert_not_called()
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_delete_duty_awaiting_approval_raises_error(uow):
    """Không cho phép xóa ca trực khi đang AWAITING_APPROVAL."""
    duty = CleaningDuty(
        id=11,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.AWAITING_APPROVAL,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = DeleteDutyCommandHandler(duty_repo=repo, uow=uow)

    with pytest.raises(InvalidStateTransitionError) as exc_info:
        await handler.execute(duty_id=11)

    assert "đang chờ Admin/HR duyệt" in exc_info.value.message
    repo.update.assert_not_awaited()
    repo.delete.assert_not_called()
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_delete_duty_success_sets_cancelled(uow):
    """Test xóa ca trực nhật: chuyển sang CANCELLED để lưu vào lịch sử."""
    duty = CleaningDuty(
        id=12,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = DeleteDutyCommandHandler(duty_repo=repo, uow=uow)

    success = await handler.execute(duty_id=12)

    assert success is True
    assert duty.status == DutyStatus.CANCELLED
    repo.update.assert_awaited_once_with(duty)
    assert uow.commits == 1


@pytest.mark.asyncio
async def test_restore_duty_success(uow):
    """Test hồi phục ca trực nhật từ CANCELLED về PENDING."""
    duty = CleaningDuty(
        id=13,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.CANCELLED,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = RestoreDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(duty_id=13)

    assert result is not None
    assert duty.status == DutyStatus.PENDING
    assert result.status == DutyStatus.PENDING.value
    repo.update.assert_awaited_once_with(duty)
    assert uow.tracked_types == ["duty"]


@pytest.mark.asyncio
async def test_restore_duty_requires_cancelled_status(uow):
    """Chỉ ca trực đang CANCELLED mới được hồi phục."""
    duty = CleaningDuty(
        id=14,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = RestoreDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    with pytest.raises(ValidationDomainError) as exc_info:
        await handler.execute(duty_id=14)

    assert "trạng thái CANCELLED" in exc_info.value.message
    repo.update.assert_not_awaited()
    assert uow.commits == 0


# --------------------------------------------------------------------------
# Update / Create (batch)
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_duty_success(uow):
    """Cập nhật ca trực nhật: checklist, note."""
    duty = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.PENDING,
        note="Ghi chú cũ",
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = duty
    handler = UpdateDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        duty_id=1,
        data=DutyUpdate(
            checklist=[DutyChecklistItem(id="fans", title="Lau quạt", checked=True)],
            note="Phân công mới",
        ),
    )

    assert any(item.title == "Lau quạt" and item.checked for item in result.checklist)
    assert result.note == "Phân công mới"
    repo.update.assert_awaited_once_with(duty)


@pytest.mark.asyncio
async def test_update_duty_use_case_with_time(uow):
    """Test cập nhật giờ bắt đầu và kết thúc của ca trực."""
    existing_duty = CleaningDuty(
        id=1,
        duty_date=date(2026, 10, 20),
        team_ids=[12],
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = existing_duty
    handler = UpdateDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12)),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        duty_id=1,
        data=DutyUpdate(
            start_time=time(18, 0),
            end_time=time(19, 0),
            note="Cập nhật giờ",
        ),
    )

    assert result.start_time == time(18, 0)
    assert result.end_time == time(19, 0)
    assert result.note == "Cập nhật giờ"
    repo.update.assert_awaited_once_with(existing_duty)


@pytest.mark.asyncio
async def test_update_duty_use_case_persists_schedule_change(uow):
    """Admin/HR đổi ngày/giờ ca trực -> thay đổi được lưu qua repository."""
    existing_duty = CleaningDuty(
        id=99,
        duty_date=date(2026, 10, 20),
        start_time=time(17, 30),
        end_time=time(19, 30),
        team_ids=[14],
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.get_by_id.return_value = existing_duty
    handler = UpdateDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(14, team_name="Gen 2 - thứ 4")),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        duty_id=99,
        data=DutyUpdate(
            duty_date=date(2026, 10, 22),
            start_time=time(18, 0),
            end_time=time(20, 0),
            note="Đổi sang tối thứ 5 nhé",
        ),
    )

    assert result.id == 99
    assert result.duty_date == date(2026, 10, 22)
    assert result.start_time == time(18, 0)
    assert result.end_time == time(20, 0)
    assert result.note == "Đổi sang tối thứ 5 nhé"
    repo.update.assert_awaited_once_with(existing_duty)
    assert uow.commits == 1


@pytest.mark.asyncio
async def test_batch_create_duty_use_case(uow):
    """Test tạo ca trực nhật tự do cho nhiều nhóm cùng lúc kèm giờ bắt đầu & kết thúc."""
    repo = _duty_repo(saved_id=101)
    handler = CreateDutyCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(_team(12), _team(13, team_name="Gen 2 - Nhóm 2")),
        user_query=_users_query(),
        meeting_query=_meetings_query(),
    )

    result = await handler.execute(
        DutyCreate(
            team_ids=[12, 13],
            duty_date=date(2026, 10, 20),
            start_time=time(17, 0),
            end_time=time(18, 30),
            checklist=[DutyChecklistItem(id="1", title="Quét sàn", checked=True)],
            note="Phân công nhiều nhóm cùng dọn",
        )
    )

    assert result.id == 101
    assert result.team_ids == [12, 13]
    assert result.team_names == [
        "Gen 2 - thứ 3 - 17h30 - 19h30",
        "Gen 2 - Nhóm 2",
    ]
    assert result.start_time == time(17, 0)
    assert result.end_time == time(18, 30)
    assert result.status == DutyStatus.PENDING.value
    repo.add.assert_awaited_once()
    scheduled = uow.events_of(DutyScheduledEvent)
    assert len(scheduled) == 1
    assert scheduled[0].duty_id == 101


# --------------------------------------------------------------------------
# CheckOverdueDutiesCommandHandler
# --------------------------------------------------------------------------


def _overdue_handler(
    repo: MagicMock,
    uow: FakeAsyncUnitOfWork,
    *teams: TeamSummaryDto,
    meeting_query: MagicMock | None = None,
) -> CheckOverdueDutiesCommandHandler:
    return CheckOverdueDutiesCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=_teams_query(*teams) if teams else _teams_query(),
        meeting_query=meeting_query or _meetings_query(),
    )


@pytest.mark.asyncio
async def test_check_overdue_duties_penalizes_responsible_and_not_absent(uow):
    """
    Ca trực gắn meeting chưa nộp ảnh -> phạt các học viên được phân công
    (responsible_ids). Học viên vắng mặt không được phân công (user 103)
    không bị phạt; mốc thời gian vi phạm lấy từ giờ kết thúc meeting.
    """
    target_date = date(2026, 10, 19)
    duty = CleaningDuty(
        id=1,
        duty_date=target_date,
        team_ids=[12],
        meeting_id=99,
        status=DutyStatus.PENDING,
        responsible_ids=[101, 102],
    )
    repo = _duty_repo()
    repo.list_pending_overdue.return_value = [duty]
    summary = _meeting_summary(
        meeting_id=99,
        start_time=datetime(2026, 10, 19, 10, 30, tzinfo=UTC),
        end_time=datetime(2026, 10, 19, 12, 30, tzinfo=UTC),
    )
    handler = _overdue_handler(
        repo,
        uow,
        _team(12),
        meeting_query=_meetings_query(summary),
    )

    violations_count = await handler.execute(target_date=target_date)

    assert violations_count == 2
    assert duty.status == DutyStatus.VIOLATED
    repo.update.assert_awaited_once_with(duty)
    overdue = uow.events_of(DutyOverdueDetectedEvent)
    assert len(overdue) == 1
    assert set(overdue[0].user_ids) == {101, 102}
    assert 103 not in overdue[0].user_ids
    assert overdue[0].occurred_at == datetime(2026, 10, 19, 12, 30, tzinfo=UTC)
    assert overdue[0].reason == ("Không hoàn thành trực nhật phòng Lab ngày 19/10/2026")


@pytest.mark.asyncio
async def test_check_overdue_duties_skips_when_completed(uow):
    """Ca trực đã COMPLETED thì không quét vi phạm."""
    target_date = date(2026, 10, 19)
    repo = _duty_repo()
    handler = _overdue_handler(repo, uow, _team(12))

    violations_count = await handler.execute(target_date=target_date)
    assert violations_count == 0
    repo.update.assert_not_awaited()
    assert uow.commits == 0

    completed = CleaningDuty(
        id=2,
        duty_date=target_date,
        team_ids=[12],
        status=DutyStatus.COMPLETED,
    )
    repo.list_pending_overdue.return_value = [completed]
    violations_count = await handler.execute(target_date=target_date)
    assert violations_count == 0
    assert completed.status == DutyStatus.COMPLETED
    repo.update.assert_not_awaited()


@pytest.mark.asyncio
async def test_check_overdue_duties_includes_transferred_students_and_excludes_trainers(
    uow,
):
    """
    Test xử lý đúng đối tượng bị phạt theo đầu việc được giao:
    - Học viên nhóm trực có đầu việc chưa hoàn thành: 101, 102 -> BỊ PHẠT
    - Học viên nhóm khác đổi ca sang được giao việc: 888 -> VẪN BỊ PHẠT
    - Học viên đã hoàn thành đầu việc: 103 (checked) -> KHÔNG BỊ PHẠT
    - Học viên nghỉ có phép, đầu việc đánh dấu completed: 104 -> KHÔNG BỊ PHẠT
    - Trainer (999) không được giao việc -> KHÔNG BỊ PHẠT
    => Tổng số bị phạt là 3: {101, 102, 888}.
    """
    target_date = date(2026, 10, 19)
    duty = CleaningDuty(
        id=5,
        duty_date=target_date,
        team_ids=[12],
        meeting_id=100,
        status=DutyStatus.PENDING,
        responsible_ids=[101, 102, 103, 104],
        checklist=[
            DutyChecklistItem(id="floor", title="Quét sàn", assignee_id=101),
            DutyChecklistItem(id="tables", title="Lau bàn", assignee_id=102),
            DutyChecklistItem(id="windows", title="Lau kính", assignee_id=888),
            DutyChecklistItem(
                id="fans", title="Lau quạt", assignee_id=103, checked=True
            ),
            DutyChecklistItem(
                id="cabinets",
                title="Sắp xếp tủ",
                assignee_id=104,
                completed=True,
            ),
        ],
    )
    repo = _duty_repo()
    repo.list_pending_overdue.return_value = [duty]
    team_query = _teams_query(_team(12))
    meeting_query = _meetings_query(_meeting_summary(100))
    handler = CheckOverdueDutiesCommandHandler(
        duty_repo=repo,
        uow=uow,
        team_query=team_query,
        meeting_query=meeting_query,
    )

    violations_count = await handler.execute(target_date=target_date)

    assert violations_count == 3
    overdue = uow.events_of(DutyOverdueDetectedEvent)
    assert len(overdue) == 1
    penalized = set(overdue[0].user_ids)
    assert penalized == {101, 102, 888}
    assert 999 not in penalized  # Trainer không bị phạt
    assert 103 not in penalized  # Người vắng mặt không bị phạt
    assert 104 not in penalized  # Người nghỉ có phép không bị phạt
    # Selection came from checklist assignees, no team fallback needed.
    team_query.get_team.assert_not_awaited()


@pytest.mark.asyncio
async def test_check_overdue_duties_cancels_meeting_duty_without_participants(
    uow,
):
    """Buổi học không có học viên chịu trách nhiệm nào (cả lớp nghỉ / buổi học bị hủy) -> Ca chuyển CANCELLED, KHÔNG phạt ai."""
    target_date = date(2026, 10, 19)
    duty = CleaningDuty(
        id=6,
        duty_date=target_date,
        team_ids=[12],
        meeting_id=101,
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.list_pending_overdue.return_value = [duty]
    meeting_query = _meetings_query(_meeting_summary(101))
    handler = _overdue_handler(
        repo,
        uow,
        _team(12, member_ids=()),
        meeting_query=meeting_query,
    )

    violations_count = await handler.execute(target_date=target_date)

    assert violations_count == 0
    assert duty.status == DutyStatus.CANCELLED
    repo.update.assert_awaited_once_with(duty)
    assert uow.events_of(DutyOverdueDetectedEvent) == []
    meeting_query.get_meeting_summary.assert_not_awaited()


@pytest.mark.asyncio
async def test_check_overdue_duties_standalone_duty_penalizes_team_members(
    uow,
):
    """Ca trực tự do không có meeting: phạt tất cả thành viên trong nhóm trực."""
    target_date = date(2026, 10, 19)
    duty = CleaningDuty(
        id=7,
        duty_date=target_date,
        team_ids=[12],
        meeting_id=None,
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.list_pending_overdue.return_value = [duty]
    handler = _overdue_handler(repo, uow, _team(12))

    violations_count = await handler.execute(target_date=target_date)

    assert violations_count == 3
    overdue = uow.events_of(DutyOverdueDetectedEvent)
    assert len(overdue) == 1
    assert set(overdue[0].user_ids) == {101, 102, 103}
    expected_occurred_at = datetime.combine(
        target_date, time(23, 59, 59), tzinfo=_VN_TZ
    ).astimezone(UTC)
    assert overdue[0].occurred_at == expected_occurred_at
    assert duty.status == DutyStatus.VIOLATED


@pytest.mark.asyncio
async def test_check_overdue_duties_standalone_cancels_if_team_has_no_members(
    uow,
):
    """Ca trực tự do nhưng nhóm không có thành viên nào -> Chuyển CANCELLED."""
    target_date = date(2026, 10, 19)
    duty = CleaningDuty(
        id=8,
        duty_date=target_date,
        team_ids=[99],
        meeting_id=None,
        status=DutyStatus.PENDING,
    )
    repo = _duty_repo()
    repo.list_pending_overdue.return_value = [duty]
    handler = _overdue_handler(repo, uow)

    violations_count = await handler.execute(target_date=target_date)

    assert violations_count == 0
    repo.update.assert_awaited_once_with(duty)
    assert duty.status == DutyStatus.CANCELLED
    assert uow.events_of(DutyOverdueDetectedEvent) == []


@pytest.mark.asyncio
async def test_check_overdue_duties_penalizes_rejected_duty_not_resubmitted(
    uow,
):
    """Ca trực bị REJECTED mà đến hạn quét không nộp lại -> bị phạt."""
    target_date = date(2026, 10, 19)
    duty = CleaningDuty(
        id=9,
        duty_date=target_date,
        team_ids=[12],
        meeting_id=None,
        status=DutyStatus.REJECTED,
    )
    repo = _duty_repo()
    repo.list_pending_overdue.return_value = [duty]
    handler = _overdue_handler(repo, uow, _team(12))

    violations_count = await handler.execute(target_date=target_date)

    assert violations_count == 3
    assert duty.status == DutyStatus.VIOLATED


@pytest.mark.asyncio
async def test_check_overdue_duties_default_target_date_delays_2_days(uow):
    """Khi target_date is None, handler tự động quét ngày (today - 2 ngày) với mốc 22:00."""
    repo = _duty_repo()
    handler = _overdue_handler(repo, uow, _team(12))

    now_vn = datetime.now(UTC).astimezone(_VN_TZ)
    expected_target_date = now_vn.date() - timedelta(
        days=DUTY_VIOLATION_CHECK_DELAY_DAYS
    )

    await handler.execute()

    repo.list_pending_overdue.assert_awaited_once_with(
        expected_target_date, time(22, 0)
    )


# --------------------------------------------------------------------------
# Outbox notification handlers (duty fan-out moved out of command handlers)
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_on_meeting_schedule_updated_reschedules_duty_and_notifies_assigned_only(
    uow,
):
    """
    Kiểm tra khi lịch meeting thay đổi ngày/giờ -> outbox handler tự động
    cập nhật ca trực liên kết và chỉ gửi thông báo cho học viên được phân
    công trực (assigned_user_ids): trainer và học viên không tham gia
    (không được phân công) không nhận thông báo.
    """
    linked_duty = CleaningDuty(
        id=77,
        duty_date=date(2026, 10, 20),
        start_time=time(17, 30),
        end_time=time(19, 30),
        team_ids=[12],
        meeting_id=500,
        status=DutyStatus.PENDING,
        responsible_ids=[101, 102, 105],
    )
    repo = _duty_repo()
    repo.get_by_meeting_id.return_value = [linked_duty]
    dispatcher = AsyncMock()
    dedup = MagicMock()
    dedup.exists = AsyncMock(return_value=False)
    handler = OnMeetingScheduleUpdatedDutyHandler(
        duty_repo=repo,
        uow=uow,
        user_query=_users_query(_user(101), _user(102), _user(105)),
        dispatcher=dispatcher,
        dedup=dedup,
    )

    # Meeting được đổi sang ngày 2026-10-23 từ 18:00 đến 20:00 (giờ VN).
    event = MeetingScheduleUpdatedEvent(
        meeting_id=500,
        title="Sinh hoạt định kỳ Gen 2",
        start_time=datetime(2026, 10, 23, 11, 0, tzinfo=UTC),
        end_time=datetime(2026, 10, 23, 13, 0, tzinfo=UTC),
    )

    await handler.handle(_outbox_record(event, "meeting.schedule_updated.v1", "500"))

    # 1. Ca trực linked_duty phải được tự động cập nhật ngày & giờ mới
    assert linked_duty.duty_date == date(2026, 10, 23)
    assert linked_duty.start_time == time(18, 0)
    assert linked_duty.end_time == time(20, 0)
    repo.update.assert_awaited_once_with(linked_duty)
    assert uow.commits == 1

    # 2. Thông báo gửi đúng 3 học viên được phân công (101, 102, 105).
    assert dispatcher.dispatch.await_count == 3
    sent_user_ids = {
        call.args[1].user_id for call in dispatcher.dispatch.await_args_list
    }
    assert sent_user_ids == {101, 102, 105}
    assert 999 not in sent_user_ids  # trainer không nhận thông báo

    payload = dispatcher.dispatch.await_args_list[0].args[1]
    assert payload.title == "Lịch trực nhật đã được cập nhật"
    assert "23/10/2026" in payload.content
    assert "18:00 - 20:00" in payload.content
    assert dedup.exists.await_count == 3


@pytest.mark.asyncio
async def test_on_meeting_schedule_updated_excludes_unassigned_and_dedups(
    uow,
):
    """Học viên không được phân công ca trực (vd: xin vắng/đổi buổi) không nhận thông báo; trùng nội dung thì bỏ qua (dedup)."""
    linked_duty = CleaningDuty(
        id=77,
        duty_date=date(2026, 10, 20),
        start_time=time(17, 30),
        end_time=time(19, 30),
        team_ids=[12],
        meeting_id=600,
        status=DutyStatus.PENDING,
        responsible_ids=[101, 102],
    )
    repo = _duty_repo()
    repo.get_by_meeting_id.return_value = [linked_duty]
    dispatcher = AsyncMock()
    dedup = MagicMock()
    dedup.exists = AsyncMock(
        side_effect=lambda *, user_id, title, content: user_id == 102
    )
    handler = OnMeetingScheduleUpdatedDutyHandler(
        duty_repo=repo,
        uow=uow,
        user_query=_users_query(_user(101), _user(102)),
        dispatcher=dispatcher,
        dedup=dedup,
    )

    event = MeetingScheduleUpdatedEvent(
        meeting_id=600,
        title="Sinh hoạt Gen 2 thứ 3",
        start_time=datetime(2026, 10, 23, 11, 0, tzinfo=UTC),
        end_time=datetime(2026, 10, 23, 13, 0, tzinfo=UTC),
    )

    await handler.handle(_outbox_record(event, "meeting.schedule_updated.v1", "600"))

    # Phải gửi cho 101. Tuyệt đối KHÔNG gửi cho 102 (dedup) cũng như
    # 103 (xin vắng) và 104 (chuyển buổi) vì họ không được phân công.
    sent_user_ids = {
        call.args[1].user_id for call in dispatcher.dispatch.await_args_list
    }
    assert sent_user_ids == {101}
    assert dispatcher.dispatch.await_count == 1


@pytest.mark.asyncio
async def test_on_duty_scheduled_notifies_responsible_users(uow):
    """Test gửi thông báo khi tạo lịch trực nhật: chỉ học viên được phân công nhận thông báo, đã dedup hoặc không tìm thấy user thì bỏ qua."""
    event = DutyScheduledEvent(
        duty_id=88,
        meeting_id=None,
        responsible_user_ids=(201, 202, 203),
        duty_date=datetime(2026, 10, 22, 7, 0, tzinfo=UTC),
    )
    dispatcher = AsyncMock()
    dedup = MagicMock()
    dedup.exists = AsyncMock(
        side_effect=lambda *, user_id, title, content: user_id == 203
    )
    handler = OnDutyScheduledNotificationHandler(
        user_query=_users_query(_user(201), _user(203)),
        dispatcher=dispatcher,
        dedup=dedup,
    )

    await handler.handle(_outbox_record(event, "duty.scheduled.v1", "88", "duty"))

    assert dispatcher.dispatch.await_count == 1
    call = dispatcher.dispatch.await_args
    assert call.args[0].id == 201
    payload = call.args[1]
    assert payload.user_id == 201
    assert payload.title == "Lịch trực nhật mới"
    assert "22/10/2026" in payload.content
    assert "#88" in payload.content
