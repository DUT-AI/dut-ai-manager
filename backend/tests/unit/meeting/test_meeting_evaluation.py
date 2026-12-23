"""Unit tests for meeting evaluation commands, queries, deadline checks and
evaluation permission.

Modern entry points are the CQRS handlers re-exported from
``app.meeting.application``; overdue evaluations are recorded as outbox events
(``MeetingEvaluationOverdueDetectedEvent``) on the meeting aggregate — violation
rows are created downstream by the violation outbox handler.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.core.permissions import MeetingPermission
from app.core.principal import AuthPrincipal, PrincipalType
from app.meeting.application import (
    CheckEvaluationDeadlineCommandHandler,
    GetMeetingEvaluationSummaryQueryHandler,
    GetMeetingOverallEvaluationQueryHandler,
    GetMyEvaluationResultQueryHandler,
    GetMySubmittedEvaluationQueryHandler,
    SubmitMeetingOverallEvaluationCommandHandler,
    SubmitTraineeEvaluationCommandHandler,
)
from app.meeting.contracts import (
    MeetingEvaluationOverdueDetectedEvent,
    MeetingSummaryDto,
    ParticipantEnrollmentDto,
)
from app.meeting.controllers.dependencies import (
    check_meeting_evaluation_permission,
    check_meeting_ownership,
)
from app.meeting.domain.constants import (
    MEETING_EVALUATION_DEADLINE_HOURS,
    MEETING_EVALUATION_SCAN_WINDOW_DAYS,
)
from app.meeting.domain.evaluation import (
    EvaluationScoreItem,
    MeetingEvaluation,
    MeetingOverallEvaluation,
)
from app.meeting.domain.meeting import Meeting
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.policy import MeetingAuthorizationPolicy
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    EvaluationCriteriaCode,
    EvaluationCriterion,
    EvaluationType,
    ParticipantRole,
    PunctualityStatus,
)
from app.meeting.schemas import (
    EvaluationScoreItemSubmitDto,
    SubmitMeetingOverallEvaluationRequest,
    TraineeSubmitEvaluationRequest,
)
from app.reminder.application.scanners.meeting_evaluation_scanner import (
    MeetingEvaluationTaskScanner,
)
from app.reminder.domain.entity import ReminderStage, TaskType
from app.shared.domain.exceptions import (
    ForbiddenError,
    ValidationDomainError,
    get_http_status_for_domain_error,
)


def _ended_meeting(participants: list[MeetingParticipant] | None = None) -> Meeting:
    """Meeting đã kết thúc 1 giờ trước, cổng đánh giá còn mở (deadline +24h)."""
    return Meeting(
        id=1,
        title="Python 101",
        start_time=datetime.now(UTC) - timedelta(hours=3),
        end_time=datetime.now(UTC) - timedelta(hours=1),
        enable_evaluation=True,
        created_by=10,
        participants=participants
        or [
            MeetingParticipant(
                id=10,
                user_id=10,
                role=ParticipantRole.TRAINER,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
            MeetingParticipant(
                id=20,
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
        ],
    )


def _scores(*codes: str, score: int = 5) -> list[EvaluationScoreItemSubmitDto]:
    return [EvaluationScoreItemSubmitDto(criteria_code=c, score=score) for c in codes]


def _user_query() -> AsyncMock:
    user_query = AsyncMock()
    user_query.get_summaries_by_ids.return_value = {}
    user_query.get_summary.return_value = None
    return user_query


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_anonymous(fake_uow):
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = _ended_meeting()
    evaluation_repo = AsyncMock()
    evaluation_repo.get_by_meeting_and_users.return_value = None
    evaluation_repo.save.side_effect = lambda e: e

    handler = SubmitTraineeEvaluationCommandHandler(
        meeting_repo, evaluation_repo, fake_uow, _user_query()
    )
    result = await handler.execute(
        meeting_id=1,
        reviewer_id=20,
        data=TraineeSubmitEvaluationRequest(
            target_user_id=10,
            is_anonymous=True,
            scores=_scores(
                EvaluationCriteriaCode.CONTENT_QUALITY,
                EvaluationCriteriaCode.TEACHING_METHOD,
                EvaluationCriteriaCode.CLASS_ATMOSPHERE,
                EvaluationCriteriaCode.PRACTICAL_VALUE,
            ),
            feedback_text="Thầy giảng rất hay",
        ),
    )

    assert result.is_anonymous is True
    # Owner (reviewer) vẫn thấy reviewer_id của chính mình
    assert result.reviewer_id == 20
    assert result.average_score == 5.0
    evaluation_repo.save.assert_awaited_once()
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_blocks_self_evaluation(fake_uow):
    meeting = _ended_meeting()
    meeting.participants.append(
        MeetingParticipant(id=11, user_id=10, role=ParticipantRole.TRAINEE)
    )
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = meeting
    evaluation_repo = AsyncMock()

    handler = SubmitTraineeEvaluationCommandHandler(
        meeting_repo, evaluation_repo, fake_uow, _user_query()
    )
    with pytest.raises(ValidationDomainError, match="Không thể tự đánh giá chính mình"):
        await handler.execute(
            meeting_id=1,
            reviewer_id=10,
            data=TraineeSubmitEvaluationRequest(
                target_user_id=10,
                scores=_scores(EvaluationCriteriaCode.CONTENT_QUALITY),
            ),
        )
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_blocks_non_trainer_target(fake_uow):
    meeting = _ended_meeting()
    meeting.participants.append(
        MeetingParticipant(
            id=30,
            user_id=30,
            role=ParticipantRole.TRAINEE,
            attendance_status=AttendanceStatus.CHECKED_IN,
            punctuality_status=PunctualityStatus.ON_TIME,
        )
    )
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = meeting
    evaluation_repo = AsyncMock()

    handler = SubmitTraineeEvaluationCommandHandler(
        meeting_repo, evaluation_repo, fake_uow, _user_query()
    )
    with pytest.raises(
        ValidationDomainError, match="không phải là Trainer của buổi học này"
    ):
        await handler.execute(
            meeting_id=1,
            reviewer_id=20,
            data=TraineeSubmitEvaluationRequest(
                target_user_id=30,
                scores=_scores(EvaluationCriteriaCode.CONTENT_QUALITY),
            ),
        )
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_blocks_not_checked_in_trainee(fake_uow):
    """Học viên chưa điểm danh thực tế (NOT_CHECKED_IN) không được gửi đánh giá Trainer."""
    meeting = _ended_meeting(
        participants=[
            MeetingParticipant(
                id=10,
                user_id=10,
                role=ParticipantRole.TRAINER,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
            MeetingParticipant(
                id=20,
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                punctuality_status=PunctualityStatus.PENDING,
            ),
        ]
    )
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = meeting
    evaluation_repo = AsyncMock()

    handler = SubmitTraineeEvaluationCommandHandler(
        meeting_repo, evaluation_repo, fake_uow, _user_query()
    )
    with pytest.raises(ValidationDomainError, match="đã tham gia buổi học thực tế"):
        await handler.execute(
            meeting_id=1,
            reviewer_id=20,
            data=TraineeSubmitEvaluationRequest(
                target_user_id=10,
                scores=_scores(EvaluationCriteriaCode.CONTENT_QUALITY),
            ),
        )
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_submit_meeting_overall_evaluation_unauthorized(fake_uow):
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = _ended_meeting()
    overall_eval_repo = AsyncMock()

    handler = SubmitMeetingOverallEvaluationCommandHandler(
        meeting_repo, overall_eval_repo, fake_uow, _user_query()
    )
    with pytest.raises(
        ForbiddenError,
        match="Chỉ Giảng viên \\(Trainer\\) phụ trách buổi học mới có quyền đánh giá buổi học này",
    ) as exc_info:
        await handler.execute(
            meeting_id=1,
            trainer_id=20,
            data=SubmitMeetingOverallEvaluationRequest(
                scores=_scores("ABSORPTION_COMPREHENSION"),
            ),
        )
    assert get_http_status_for_domain_error(exc_info.value) == 403
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_submit_meeting_overall_evaluation_blocks_creator_not_trainer(fake_uow):
    """Người tạo buổi học (không phải Trainer phụ trách) không được gửi đánh giá tổng quan."""
    meeting = _ended_meeting()
    meeting.created_by = 99
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = meeting
    overall_eval_repo = AsyncMock()

    handler = SubmitMeetingOverallEvaluationCommandHandler(
        meeting_repo, overall_eval_repo, fake_uow, _user_query()
    )
    with pytest.raises(ForbiddenError) as exc_info:
        await handler.execute(
            meeting_id=1,
            trainer_id=99,
            data=SubmitMeetingOverallEvaluationRequest(
                scores=_scores("ABSORPTION_COMPREHENSION"),
            ),
        )
    assert get_http_status_for_domain_error(exc_info.value) == 403
    assert fake_uow.commits == 0


@pytest.mark.asyncio
async def test_get_my_evaluation_result_locked_until_evaluated():
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = _ended_meeting()
    evaluation_repo = AsyncMock()
    # Trainee chưa đánh giá Trainer
    evaluation_repo.get_by_meeting.return_value = []

    handler = GetMyEvaluationResultQueryHandler(
        meeting_repo, evaluation_repo, _user_query()
    )
    with pytest.raises(
        ForbiddenError,
        match="hoàn thành đánh giá Trainer trước khi xem kết quả",
    ) as exc_info:
        await handler.execute(meeting_id=1, current_user_id=20)
    assert get_http_status_for_domain_error(exc_info.value) == 403


def test_evaluation_criterion_value_object():
    # 1. Mã chuẩn
    c1 = EvaluationCriterion.from_code(EvaluationCriteriaCode.ATTENDANCE_CONDUCT)
    assert c1.code == "ATTENDANCE_CONDUCT"
    assert c1.name == "Chuyên cần & Tác phong"
    assert c1.evaluation_type == EvaluationType.TRAINER_TO_TRAINEE

    # 2. Mã có prefix cũ
    c2 = EvaluationCriterion.from_code("TRAINEE_TO_TRAINER_CONTENT")
    assert c2.code == "TRAINEE_TO_TRAINER_CONTENT"
    assert c2.name == "Chất lượng Nội dung bài học"
    assert c2.evaluation_type == EvaluationType.TRAINEE_TO_TRAINER


@pytest.mark.asyncio
async def test_get_meeting_evaluation_summary_query():
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = Meeting(
        id=10,
        title="Architecture Workshop",
        start_time=datetime.now(UTC) - timedelta(hours=3),
        end_time=datetime.now(UTC) - timedelta(hours=1),
        enable_evaluation=True,
    )

    # 1 phiếu Trainer -> Trainee
    trainer_eval = MeetingEvaluation(
        id=1,
        meeting_id=10,
        reviewer_id=1,
        target_user_id=2,
        evaluation_type=EvaluationType.TRAINER_TO_TRAINEE,
        average_score=4.0,
        scores=[
            EvaluationScoreItem(criteria_code="ATTENDANCE_CONDUCT", score=4),
            EvaluationScoreItem(criteria_code="INTERACTION_CONTRIBUTION", score=4),
        ],
    )
    # 1 phiếu Trainee -> Trainer
    trainee_eval = MeetingEvaluation(
        id=2,
        meeting_id=10,
        reviewer_id=2,
        target_user_id=1,
        evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
        average_score=5.0,
        scores=[
            EvaluationScoreItem(criteria_code="CONTENT_QUALITY", score=5),
            EvaluationScoreItem(criteria_code="TEACHING_METHOD", score=5),
        ],
    )

    evaluation_repo = AsyncMock()
    evaluation_repo.get_by_meeting.return_value = [trainer_eval, trainee_eval]
    overall_eval_repo = AsyncMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    handler = GetMeetingEvaluationSummaryQueryHandler(
        meeting_repo, evaluation_repo, overall_eval_repo, _user_query()
    )
    result = await handler.execute(meeting_id=10)

    assert result.total_evaluations == 2
    assert result.overall_average_score == 4.5
    assert result.total_trainer_evaluations == 1
    assert result.total_trainee_evaluations == 1
    assert result.trainer_average_score == 4.0
    assert result.trainee_average_score == 5.0
    assert len(result.criteria_breakdown) == 4

    trainer_breakdowns = [
        c
        for c in result.criteria_breakdown
        if c.evaluation_type == "TRAINER_TO_TRAINEE"
    ]
    trainee_breakdowns = [
        c
        for c in result.criteria_breakdown
        if c.evaluation_type == "TRAINEE_TO_TRAINER"
    ]
    assert len(trainer_breakdowns) == 2
    assert len(trainee_breakdowns) == 2


@pytest.mark.asyncio
async def test_submit_meeting_overall_evaluation_success(fake_uow):
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = _ended_meeting()

    overall_eval_repo = AsyncMock()
    overall_eval_repo.get_by_meeting_id.return_value = None
    overall_eval_repo.save.side_effect = lambda e: e

    handler = SubmitMeetingOverallEvaluationCommandHandler(
        meeting_repo, overall_eval_repo, fake_uow, _user_query()
    )
    scores = [
        EvaluationScoreItemSubmitDto(
            criteria_code=EvaluationCriteriaCode.ATTENDANCE_CONDUCT, score=5
        ),
        EvaluationScoreItemSubmitDto(
            criteria_code=EvaluationCriteriaCode.INTERACTION_CONTRIBUTION, score=4
        ),
        EvaluationScoreItemSubmitDto(
            criteria_code=EvaluationCriteriaCode.ABSORPTION_COMPREHENSION, score=5
        ),
        EvaluationScoreItemSubmitDto(
            criteria_code=EvaluationCriteriaCode.PRE_CLASS_PREPARATION, score=4
        ),
    ]

    result = await handler.execute(
        meeting_id=1,
        trainer_id=10,
        data=SubmitMeetingOverallEvaluationRequest(
            scores=scores,
            general_feedback="Lớp học hoàn thành tốt.",
        ),
    )

    assert result.meeting_id == 1
    assert result.trainer_id == 10
    assert result.average_score == 4.5
    assert result.general_feedback == "Lớp học hoàn thành tốt."
    assert fake_uow.commits == 1

    # GetMeetingOverallEvaluationQueryHandler đọc lại phiếu vừa lưu
    overall_eval_repo.get_by_meeting_id.return_value = MeetingOverallEvaluation(
        id=1,
        meeting_id=1,
        trainer_id=10,
        average_score=4.5,
        scores=[
            EvaluationScoreItem(criteria_code=s.criteria_code, score=s.score)
            for s in scores
        ],
        general_feedback="Lớp học hoàn thành tốt.",
    )
    get_handler = GetMeetingOverallEvaluationQueryHandler(
        meeting_repo, overall_eval_repo, _user_query()
    )
    get_res = await get_handler.execute(meeting_id=1)
    assert get_res is not None
    assert get_res.meeting_id == 1
    assert get_res.average_score == 4.5


@pytest.mark.asyncio
async def test_check_evaluation_deadline_records_trainer_overdue_event(fake_uow):
    """Trainer chưa đánh giá tổng thể -> MeetingEvaluationOverdueDetectedEvent (TRAINER)."""
    mock_meeting = _ended_meeting(
        participants=[
            MeetingParticipant(
                id=10,
                user_id=10,
                role=ParticipantRole.TRAINER,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            )
        ]
    )
    mock_meeting.start_time = datetime.now(UTC) - timedelta(hours=30)
    mock_meeting.end_time = datetime.now(UTC) - timedelta(hours=28)

    meeting_repo = AsyncMock()
    meeting_repo.list_for_evaluation_deadline.return_value = [mock_meeting]
    meeting_repo.get_by_id.return_value = mock_meeting
    evaluation_repo = AsyncMock()
    evaluation_repo.get_by_meeting.return_value = []
    overall_eval_repo = AsyncMock()
    overall_eval_repo.exists_for_meeting.return_value = False  # Trainer chưa đánh giá

    handler = CheckEvaluationDeadlineCommandHandler(
        meeting_repo, evaluation_repo, overall_eval_repo, fake_uow
    )
    res = await handler.execute()

    assert res["meetings_scanned"] == 1
    assert res["trainer_violations_created"] == 1
    assert res["trainee_violations_created"] == 0

    overdue = fake_uow.events_of(MeetingEvaluationOverdueDetectedEvent)
    assert [(e.user_id, e.role) for e in overdue] == [(10, "TRAINER")]
    assert overdue[0].deadline_at == mock_meeting.end_time + timedelta(
        hours=MEETING_EVALUATION_DEADLINE_HOURS
    )
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_check_evaluation_deadline_records_trainee_overdue_event(fake_uow):
    """Trainee đã tham gia nhưng chưa đánh giá Trainer -> overdue event (TRAINEE)."""
    mock_meeting = _ended_meeting(
        participants=[
            MeetingParticipant(
                id=10,
                user_id=10,
                role=ParticipantRole.TRAINER,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
            MeetingParticipant(
                id=20,
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
        ]
    )
    mock_meeting.start_time = datetime.now(UTC) - timedelta(hours=30)
    mock_meeting.end_time = datetime.now(UTC) - timedelta(hours=28)

    meeting_repo = AsyncMock()
    meeting_repo.list_for_evaluation_deadline.return_value = [mock_meeting]
    meeting_repo.get_by_id.return_value = mock_meeting
    evaluation_repo = AsyncMock()
    evaluation_repo.get_by_meeting.return_value = []  # Trainee chưa đánh giá
    overall_eval_repo = AsyncMock()
    overall_eval_repo.exists_for_meeting.return_value = True  # Trainer đã đánh giá

    handler = CheckEvaluationDeadlineCommandHandler(
        meeting_repo, evaluation_repo, overall_eval_repo, fake_uow
    )
    res = await handler.execute()

    assert res["meetings_scanned"] == 1
    assert res["trainee_violations_created"] == 1
    assert res["trainer_violations_created"] == 0

    overdue = fake_uow.events_of(MeetingEvaluationOverdueDetectedEvent)
    assert [(e.user_id, e.role) for e in overdue] == [(20, "TRAINEE")]
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_check_evaluation_deadline_skips_not_checked_in_and_includes_checked_out(
    fake_uow,
):
    """NOT_CHECKED_IN không bị phạt quên đánh giá; CHECKED_OUT vẫn bị xét."""
    mock_meeting = _ended_meeting(
        participants=[
            MeetingParticipant(
                id=10,
                user_id=10,
                role=ParticipantRole.TRAINER,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
            MeetingParticipant(
                id=20,
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                punctuality_status=PunctualityStatus.PENDING,
            ),
            MeetingParticipant(
                id=21,
                user_id=21,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_OUT,
                punctuality_status=PunctualityStatus.LATE_EXCUSED,
            ),
        ]
    )
    mock_meeting.start_time = datetime.now(UTC) - timedelta(hours=30)
    mock_meeting.end_time = datetime.now(UTC) - timedelta(hours=28)

    meeting_repo = AsyncMock()
    meeting_repo.list_for_evaluation_deadline.return_value = [mock_meeting]
    meeting_repo.get_by_id.return_value = mock_meeting
    evaluation_repo = AsyncMock()
    evaluation_repo.get_by_meeting.return_value = []
    overall_eval_repo = AsyncMock()
    overall_eval_repo.exists_for_meeting.return_value = True

    handler = CheckEvaluationDeadlineCommandHandler(
        meeting_repo, evaluation_repo, overall_eval_repo, fake_uow
    )
    res = await handler.execute()

    assert res["trainee_violations_created"] == 1
    overdue = fake_uow.events_of(MeetingEvaluationOverdueDetectedEvent)
    assert [(e.user_id, e.role) for e in overdue] == [(21, "TRAINEE")]


@pytest.mark.asyncio
async def test_check_evaluation_deadline_uses_24h_bound_and_9d_window():
    """Handler gọi repo với bounds: start_bound = now - 9 ngày, end_bound = now - 24h."""
    meeting_repo = AsyncMock()
    meeting_repo.list_for_evaluation_deadline.return_value = []
    evaluation_repo = AsyncMock()
    overall_eval_repo = AsyncMock()
    uow = AsyncMock()

    handler = CheckEvaluationDeadlineCommandHandler(
        meeting_repo, evaluation_repo, overall_eval_repo, uow
    )
    res = await handler.execute()

    assert res["meetings_scanned"] == 0
    meeting_repo.list_for_evaluation_deadline.assert_awaited_once()
    start_bound, end_bound = meeting_repo.list_for_evaluation_deadline.await_args.args

    now = datetime.now(UTC)
    diff_start = (now - start_bound).total_seconds() / 86400
    assert abs(diff_start - MEETING_EVALUATION_SCAN_WINDOW_DAYS) < 0.1

    diff_end = (now - end_bound).total_seconds() / 3600
    assert abs(diff_end - MEETING_EVALUATION_DEADLINE_HOURS) < 0.1


@pytest.mark.asyncio
async def test_meeting_evaluation_scanner_filters_by_attendance_status():
    """MeetingEvaluationTaskScanner nhắc người CHECKED_IN/CHECKED_OUT, bỏ qua NOT_CHECKED_IN."""
    now = datetime(2026, 10, 21, 16, 0, 0, tzinfo=UTC)
    start_time = now - timedelta(hours=4)
    end_time = now - timedelta(hours=2)  # deadline = end + 24h -> còn 22h -> OFFSET_1D

    meeting_query = AsyncMock()
    meeting_query.list_upcoming_for_actor.return_value = [
        MeetingSummaryDto(
            id=1,
            title="Python 101",
            start_time=start_time,
            end_time=end_time,
            max_seats=10,
            available_seats=8,
            require_check_in=True,
        )
    ]
    enrollments = {
        10: ParticipantEnrollmentDto(
            meeting_id=1,
            user_id=10,
            role="TRAINER",
            attendance_status="CHECKED_IN",
            punctuality_status="ON_TIME",
            has_excused_absence=False,
            excused_late_until=None,
        ),
        20: ParticipantEnrollmentDto(
            meeting_id=1,
            user_id=20,
            role="TRAINEE",
            attendance_status="NOT_CHECKED_IN",
            punctuality_status="PENDING",
            has_excused_absence=False,
            excused_late_until=None,
        ),
        21: ParticipantEnrollmentDto(
            meeting_id=1,
            user_id=21,
            role="TRAINEE",
            attendance_status="CHECKED_OUT",
            punctuality_status="LATE_UNEXCUSED",
            has_excused_absence=False,
            excused_late_until=None,
        ),
    }
    meeting_query.get_participant_enrollment.side_effect = lambda meeting_id, user_id: (
        enrollments.get(user_id)
    )
    user_query = AsyncMock()
    user_query.list_active_user_ids.return_value = [10, 20, 21]

    scanner = MeetingEvaluationTaskScanner(meeting_query, user_query)
    candidates = await scanner.scan_pending_tasks(now=now)

    # CHECKED_IN (trainer 10) và CHECKED_OUT (trainee 21) được nhắc, NOT_CHECKED_IN (20) bị loại
    assert [c.user_id for c in candidates] == [10, 21]
    assert all(c.task_type == TaskType.MEETING_EVALUATION for c in candidates)
    assert all(c.task_id == 1 for c in candidates)
    assert all(c.deadline == end_time + timedelta(hours=24) for c in candidates)
    assert all(c.action_url == "/dashboard/meetings/1/evaluate" for c in candidates)
    assert all(ReminderStage.OFFSET_1D in c.stages for c in candidates)


def _member_principal(actor_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=actor_id,
        actor_type=PrincipalType.USER,
        name="Member User",
        email="member@dut.udn.vn",
        role_names=["member"],
        permissions=frozenset(),
    )


async def _run_evaluation_dependency(
    meeting_id: int, principal: AuthPrincipal, meeting_repo: AsyncMock
) -> None:
    dependency = getattr(
        check_meeting_evaluation_permission,
        "__dishka_orig_func__",
        check_meeting_evaluation_permission,
    )
    await dependency(
        meeting_id=meeting_id,
        current_user=principal,
        meeting_repo=meeting_repo,
    )


def _admin_principal(actor_id: int = 1) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=actor_id,
        actor_type=PrincipalType.USER,
        name="Admin User",
        email="admin@dut.udn.vn",
        role_names=["admin"],
        permissions=frozenset({MeetingPermission.MANAGE}),
    )


async def _run_ownership_dependency(
    meeting_id: int, principal: AuthPrincipal, meeting_repo: AsyncMock
) -> None:
    dependency = getattr(
        check_meeting_ownership,
        "__dishka_orig_func__",
        check_meeting_ownership,
    )
    await dependency(
        meeting_id=meeting_id,
        current_user=principal,
        meeting_repo=meeting_repo,
    )


@pytest.mark.asyncio
async def test_check_meeting_ownership_blocks_assigned_trainer():
    """Trainer được phân công (không phải Admin hay người tạo) KHÔNG có quyền quản lý/điểm danh."""
    meeting = _ended_meeting()
    meeting.created_by = 999  # Người tạo khác với trainer 10
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = meeting

    with pytest.raises(ForbiddenError) as exc_info:
        await _run_ownership_dependency(1, _member_principal(10), meeting_repo)
    assert get_http_status_for_domain_error(exc_info.value) == 403

    # Người tạo và Admin vẫn được phép
    await _run_ownership_dependency(1, _member_principal(999), meeting_repo)
    await _run_ownership_dependency(1, _admin_principal(1), meeting_repo)


@pytest.mark.asyncio
async def test_check_meeting_evaluation_permission_trainer_only():
    meeting = _ended_meeting()
    meeting.created_by = 999
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = meeting

    # Trainer phụ trách (user 10) được phép
    await _run_evaluation_dependency(1, _member_principal(10), meeting_repo)

    # Người tạo (999), Admin (1), hay Trainee (20) KHÔNG phải Trainer -> 403
    for principal in (_member_principal(999), _admin_principal(1), _member_principal(20)):
        with pytest.raises(ForbiddenError) as exc_info:
            await _run_evaluation_dependency(1, principal, meeting_repo)
        assert get_http_status_for_domain_error(exc_info.value) == 403


@pytest.mark.asyncio
async def test_get_meeting_overall_evaluation_permissions():
    meeting = _ended_meeting()
    meeting.created_by = 999
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = meeting
    overall_eval_repo = AsyncMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    handler = GetMeetingOverallEvaluationQueryHandler(
        meeting_repo, overall_eval_repo, _user_query()
    )
    # Admin và Trainer phụ trách được xem
    assert await handler.execute(meeting_id=1, actor=_admin_principal(1)) is None
    assert await handler.execute(meeting_id=1, actor=_member_principal(10)) is None

    # Trainee hoặc người tạo không phải Trainer bị chặn 403
    for principal in (_member_principal(20), _member_principal(999)):
        with pytest.raises(ForbiddenError) as exc_info:
            await handler.execute(meeting_id=1, actor=principal)
        assert get_http_status_for_domain_error(exc_info.value) == 403


@pytest.mark.asyncio
async def test_evaluation_summary_masks_anonymous_reviewer_even_for_admin():
    """Tuyệt đối ẩn danh: kể cả Admin cũng không bao giờ thấy reviewer_id/reviewer."""
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = _ended_meeting()
    anon_eval = MeetingEvaluation(
        id=7,
        meeting_id=1,
        reviewer_id=20,
        target_user_id=10,
        evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
        is_anonymous=True,
        average_score=5.0,
        scores=[EvaluationScoreItem(criteria_code="CONTENT_QUALITY", score=5)],
    )
    evaluation_repo = AsyncMock()
    evaluation_repo.get_by_meeting.return_value = [anon_eval]
    overall_eval_repo = AsyncMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    handler = GetMeetingEvaluationSummaryQueryHandler(
        meeting_repo, evaluation_repo, overall_eval_repo, _user_query()
    )
    # Kể cả khi current_user_id == 20 hoặc Admin (1), danh sách summary luôn ẩn danh
    summary = await handler.execute(meeting_id=1, current_user_id=20)
    assert len(summary.evaluations) == 1
    assert summary.evaluations[0].is_anonymous is True
    assert summary.evaluations[0].reviewer_id is None
    assert summary.evaluations[0].reviewer is None

    # Policy: chỉ Admin / meeting:manage mới được xem summary
    assert MeetingAuthorizationPolicy.can_view_evaluation_summary(_admin_principal(1)) is True
    assert MeetingAuthorizationPolicy.can_view_evaluation_summary(_member_principal(10)) is False
    assert MeetingAuthorizationPolicy.can_view_evaluation_summary(_member_principal(20)) is False


@pytest.mark.asyncio
async def test_get_my_submitted_evaluation_returns_own_submission():
    meeting_repo = AsyncMock()
    meeting_repo.get_by_id.return_value = _ended_meeting()
    anon_eval = MeetingEvaluation(
        id=8,
        meeting_id=1,
        reviewer_id=20,
        target_user_id=10,
        evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
        is_anonymous=True,
        average_score=4.5,
        scores=[EvaluationScoreItem(criteria_code="CONTENT_QUALITY", score=5)],
    )
    evaluation_repo = AsyncMock()
    evaluation_repo.get_by_meeting.return_value = [anon_eval]

    handler = GetMySubmittedEvaluationQueryHandler(
        meeting_repo, evaluation_repo, _user_query()
    )
    mine = await handler.execute(meeting_id=1, current_user_id=20)
    assert mine is not None
    assert mine.id == 8
    assert mine.reviewer_id == 20
    assert mine.is_anonymous is True

    # Người khác gọi không thấy phiếu của user 20
    other = await handler.execute(meeting_id=1, current_user_id=30)
    assert other is None
