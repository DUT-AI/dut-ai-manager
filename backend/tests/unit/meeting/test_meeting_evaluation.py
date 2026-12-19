from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from app.meeting.application.get_my_evaluation_result_use_case import (
    GetMyEvaluationResultUseCase,
)
from app.meeting.application.submit_meeting_overall_evaluation_use_case import (
    SubmitMeetingOverallEvaluationUseCase,
)
from app.meeting.application.submit_trainee_evaluation_use_case import (
    SubmitTraineeEvaluationUseCase,
)

from app.meeting.domain.entity import (
    Meeting,
    MeetingParticipant,
)
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    EvaluationType,
    ParticipantRole,
    PunctualityStatus,
)
from app.shared.application.response import BadRequestException


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_anonymous():
    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    past_start = datetime.now() - timedelta(hours=3)
    past_end = datetime.now() - timedelta(hours=1)

    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=past_start,
        end_time=past_end,
        enable_evaluation=True,
        created_by=10,
        participants=[
            MeetingParticipant(user_id=10, role=ParticipantRole.TRAINER),
            MeetingParticipant(
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
        ],
    )
    meeting_repo.get_by_id.return_value = mock_meeting
    eval_repo.get_by_meeting_and_users.return_value = None
    eval_repo.save.side_effect = lambda x: x

    use_case = SubmitTraineeEvaluationUseCase(meeting_repo, eval_repo)
    scores_data = [
        {"criteria_code": "TRAINEE_TO_TRAINER_CONTENT", "score": 5},
        {"criteria_code": "TRAINEE_TO_TRAINER_METHOD", "score": 5},
        {"criteria_code": "TRAINEE_TO_TRAINER_ATMOSPHERE", "score": 5},
        {"criteria_code": "TRAINEE_TO_TRAINER_VALUE", "score": 5},
    ]

    result = await use_case.execute(
        meeting_id=1,
        reviewer_id=20,
        target_user_id=10,
        scores_data=scores_data,
        is_anonymous=True,
        feedback_text="Thầy giảng rất hay",
    )

    assert result.is_anonymous is True
    assert result.reviewer_id == 20
    assert result.average_score == 5.0


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_blocks_self_evaluation():
    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    past_start = datetime.now() - timedelta(hours=3)
    past_end = datetime.now() - timedelta(hours=1)

    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=past_start,
        end_time=past_end,
        enable_evaluation=True,
        created_by=10,
        participants=[
            MeetingParticipant(user_id=10, role=ParticipantRole.TRAINER),
            MeetingParticipant(
                user_id=10,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
        ],
    )
    meeting_repo.get_by_id.return_value = mock_meeting

    use_case = SubmitTraineeEvaluationUseCase(meeting_repo, eval_repo)
    scores_data = [{"criteria_code": "TRAINEE_TO_TRAINER_CONTENT", "score": 5}]

    with pytest.raises(BadRequestException) as exc_info:
        await use_case.execute(
            meeting_id=1,
            reviewer_id=10,
            target_user_id=10,
            scores_data=scores_data,
        )

    assert "Không thể tự đánh giá chính mình" in str(exc_info.value)


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_blocks_non_trainer_target():
    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    past_start = datetime.now() - timedelta(hours=3)
    past_end = datetime.now() - timedelta(hours=1)

    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=past_start,
        end_time=past_end,
        enable_evaluation=True,
        created_by=10,
        participants=[
            MeetingParticipant(user_id=10, role=ParticipantRole.TRAINER),
            MeetingParticipant(
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
            MeetingParticipant(
                user_id=30,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
        ],
    )
    meeting_repo.get_by_id.return_value = mock_meeting

    use_case = SubmitTraineeEvaluationUseCase(meeting_repo, eval_repo)
    scores_data = [{"criteria_code": "TRAINEE_TO_TRAINER_CONTENT", "score": 5}]

    with pytest.raises(BadRequestException) as exc_info:
        await use_case.execute(
            meeting_id=1,
            reviewer_id=20,
            target_user_id=30,
            scores_data=scores_data,
        )

    assert "Người được đánh giá không phải là Trainer" in str(exc_info.value)


@pytest.mark.asyncio
async def test_submit_meeting_overall_evaluation_unauthorized():
    meeting_repo = MagicMock()
    overall_eval_repo = MagicMock()

    past_start = datetime.now() - timedelta(hours=3)
    past_end = datetime.now() - timedelta(hours=1)

    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=past_start,
        end_time=past_end,
        enable_evaluation=True,
        created_by=10,
        participants=[
            MeetingParticipant(user_id=10, role=ParticipantRole.TRAINER),
            MeetingParticipant(
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
        ],
    )
    meeting_repo.get_by_id.return_value = mock_meeting

    use_case = SubmitMeetingOverallEvaluationUseCase(meeting_repo, overall_eval_repo)
    scores_data = [{"criteria_code": "OVERALL_COMPREHENSION", "score": 5}]

    with pytest.raises(BadRequestException) as exc_info:
        await use_case.execute(
            meeting_id=1,
            trainer_id=20,
            scores_data=scores_data,
            is_admin=False,
        )

    assert exc_info.value.status_code == 403
    assert "Bạn không có quyền đánh giá buổi học này" in str(exc_info.value)


@pytest.mark.asyncio
async def test_get_my_evaluation_result_locked_until_evaluated():
    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=datetime.now() - timedelta(hours=3),
        end_time=datetime.now() - timedelta(hours=1),
        enable_evaluation=True,
        created_by=10,
    )
    meeting_repo.get_by_id.return_value = mock_meeting
    # Trainee chưa đánh giá Trainer
    eval_repo.get_by_meeting_and_users.return_value = None
    eval_repo.get_evaluations_by_meeting.return_value = []

    use_case = GetMyEvaluationResultUseCase(meeting_repo, eval_repo)

    with pytest.raises(BadRequestException) as exc_info:
        await use_case.execute(meeting_id=1, current_user_id=20)

    assert exc_info.value.status_code == 403


def test_evaluation_criterion_value_object():
    from app.meeting.domain.value_objects import (
        EvaluationCriteriaCode,
        EvaluationCriterion,
        EvaluationType,
    )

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
async def test_get_meeting_evaluation_summary_use_case():
    from app.meeting.application.get_meeting_evaluation_summary_use_case import (
        GetMeetingEvaluationSummaryUseCase,
    )

    from app.meeting.domain.entity import EvaluationScoreItem, MeetingEvaluation

    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None

    mock_meeting = Meeting(
        id=10,
        title="Architecture Workshop",
        start_time=datetime.now() - timedelta(hours=3),
        end_time=datetime.now() - timedelta(hours=1),
        enable_evaluation=True,
    )
    meeting_repo.get_by_id.return_value = mock_meeting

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

    eval_repo.get_evaluations_by_meeting.return_value = [trainer_eval, trainee_eval]

    use_case = GetMeetingEvaluationSummaryUseCase(
        meeting_repo, eval_repo, overall_eval_repo
    )
    result = await use_case.execute(meeting_id=10)

    assert result.total_evaluations == 2
    assert result.overall_average_score == 4.5
    assert result.total_trainer_evaluations == 1
    assert result.total_trainee_evaluations == 1
    assert result.trainer_average_score == 4.0
    assert result.trainee_average_score == 5.0
    assert len(result.criteria_breakdown) == 4

    # Kiểm tra phân loại evaluation_type trong criteria_breakdown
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
async def test_submit_meeting_overall_evaluation_success():
    from app.meeting.application.get_meeting_overall_evaluation_use_case import (
        GetMeetingOverallEvaluationUseCase,
    )
    from app.meeting.application.submit_meeting_overall_evaluation_use_case import (
        SubmitMeetingOverallEvaluationUseCase,
    )

    from app.meeting.domain.entity import MeetingOverallEvaluation

    meeting_repo = MagicMock()
    overall_repo = MagicMock()

    past_start = datetime.now() - timedelta(hours=3)
    past_end = datetime.now() - timedelta(hours=1)

    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=past_start,
        end_time=past_end,
        enable_evaluation=True,
        created_by=10,
    )
    meeting_repo.get_by_id.return_value = mock_meeting
    overall_repo.get_by_meeting_id.return_value = None
    overall_repo.exists_for_meeting.return_value = False
    overall_repo.save.side_effect = lambda x: x

    use_case = SubmitMeetingOverallEvaluationUseCase(meeting_repo, overall_repo)
    scores = [
        {"criteria_code": "ATTENDANCE_CONDUCT", "score": 5},
        {"criteria_code": "INTERACTION_CONTRIBUTION", "score": 4},
        {"criteria_code": "ABSORPTION_COMPREHENSION", "score": 5},
        {"criteria_code": "PRE_CLASS_PREPARATION", "score": 4},
    ]

    result = await use_case.execute(
        meeting_id=1,
        trainer_id=10,
        scores_data=scores,
        general_feedback="Lớp học hoàn thành tốt.",
    )

    assert result.meeting_id == 1
    assert result.trainer_id == 10
    assert result.average_score == 4.5
    assert result.general_feedback == "Lớp học hoàn thành tốt."

    # Test GetMeetingOverallEvaluationUseCase
    overall_repo.get_by_meeting_id.return_value = MeetingOverallEvaluation(
        id=1,
        meeting_id=1,
        trainer_id=10,
        average_score=4.5,
        scores=result.scores,
        general_feedback="Lớp học hoàn thành tốt.",
    )
    get_uc = GetMeetingOverallEvaluationUseCase(meeting_repo, overall_repo)
    get_res = await get_uc.execute(meeting_id=1)
    assert get_res.meeting_id == 1
    assert get_res.average_score == 4.5


@pytest.mark.asyncio
async def test_check_evaluation_deadline_creates_violation_when_trainer_missing():
    from app.meeting.application.check_evaluation_deadline_job_use_case import (
        CheckEvaluationDeadlineJobUseCase,
    )

    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None
    overall_repo = MagicMock()
    violation_repo = MagicMock()

    trainer = MeetingParticipant(
        id=10,
        user_id=10,
        meeting_id=1,
        role=ParticipantRole.TRAINER,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )
    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=datetime.now(UTC) - timedelta(hours=30),
        end_time=datetime.now(UTC) - timedelta(hours=28),
        enable_evaluation=True,
        created_by=10,
        participants=[trainer],
    )
    meeting_repo.get_meetings_for_evaluation_deadline_check.return_value = [
        mock_meeting
    ]
    eval_repo.get_evaluations_by_meeting.return_value = []
    overall_repo.exists_for_meeting.return_value = False  # Trainer chưa đánh giá
    violation_repo.exists_by_user_and_reason.return_value = False

    job = CheckEvaluationDeadlineJobUseCase(
        meeting_repo, eval_repo, overall_repo, violation_repo
    )
    res = await job.execute()

    assert res["meetings_scanned"] == 1
    assert res["trainer_violations_created"] == 1
    meeting_repo.get_meetings_for_evaluation_deadline_check.assert_called_once()
    violation_repo.exists_by_user_and_reason.assert_called_once()
    violation_repo.save.assert_called_once()
    saved_violation = violation_repo.save.call_args[0][0]
    assert "Python 101" in saved_violation.reason
    assert mock_meeting.start_time.strftime("%H:%M") in saved_violation.reason
    assert mock_meeting.end_time.strftime("%d/%m/%Y") in saved_violation.reason
    assert "trong vòng 24h" in saved_violation.reason


@pytest.mark.asyncio
async def test_check_evaluation_deadline_creates_violation_when_trainee_missing():
    from app.meeting.application.check_evaluation_deadline_job_use_case import (
        CheckEvaluationDeadlineJobUseCase,
    )

    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None
    overall_repo = MagicMock()
    violation_repo = MagicMock()

    trainer = MeetingParticipant(
        id=10,
        user_id=10,
        meeting_id=1,
        role=ParticipantRole.TRAINER,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )
    trainee = MeetingParticipant(
        id=1,
        user_id=20,
        meeting_id=1,
        role=ParticipantRole.TRAINEE,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )
    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=datetime.now(UTC) - timedelta(hours=30),
        end_time=datetime.now(UTC) - timedelta(hours=28),
        enable_evaluation=True,
        created_by=10,
        participants=[trainer, trainee],
    )
    meeting_repo.get_meetings_for_evaluation_deadline_check.return_value = [
        mock_meeting
    ]
    eval_repo.get_evaluations_by_meeting.return_value = []  # Trainee chưa đánh giá
    overall_repo.exists_for_meeting.return_value = True  # Trainer đã đánh giá
    violation_repo.exists_by_user_and_reason.return_value = False

    job = CheckEvaluationDeadlineJobUseCase(
        meeting_repo, eval_repo, overall_repo, violation_repo
    )
    res = await job.execute()

    assert res["meetings_scanned"] == 1
    assert res["trainee_violations_created"] == 1
    assert res["trainer_violations_created"] == 0
    violation_repo.save.assert_called_once()
    saved_violation = violation_repo.save.call_args[0][0]
    assert saved_violation.user_id == 20
    assert "Chưa hoàn thành đánh giá Trainer" in saved_violation.reason
    assert "trong vòng 24h" in saved_violation.reason


@pytest.mark.asyncio
async def test_check_evaluation_deadline_skips_not_checked_in_and_includes_checked_out():
    """Học viên NOT_CHECKED_IN (kể cả có đơn LATE) không bị phạt quên đánh giá; CHECKED_OUT vẫn bị xét."""
    from app.meeting.application.check_evaluation_deadline_job_use_case import (
        CheckEvaluationDeadlineJobUseCase,
    )

    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_repo = MagicMock()
    violation_repo = MagicMock()

    trainer = MeetingParticipant(
        id=10,
        user_id=10,
        meeting_id=1,
        role=ParticipantRole.TRAINER,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )
    not_checked_in_trainee = MeetingParticipant(
        id=1,
        user_id=20,
        meeting_id=1,
        role=ParticipantRole.TRAINEE,
        attendance_status=AttendanceStatus.NOT_CHECKED_IN,
        punctuality_status=PunctualityStatus.PENDING,
    )
    checked_out_late_trainee = MeetingParticipant(
        id=2,
        user_id=21,
        meeting_id=1,
        role=ParticipantRole.TRAINEE,
        attendance_status=AttendanceStatus.CHECKED_OUT,
        punctuality_status=PunctualityStatus.LATE_EXCUSED,
    )
    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=datetime.now(UTC) - timedelta(hours=30),
        end_time=datetime.now(UTC) - timedelta(hours=28),
        enable_evaluation=True,
        created_by=10,
        participants=[trainer, not_checked_in_trainee, checked_out_late_trainee],
    )
    meeting_repo.get_meetings_for_evaluation_deadline_check.return_value = [
        mock_meeting
    ]
    eval_repo.get_evaluations_by_meeting.return_value = []
    overall_repo.exists_for_meeting.return_value = True
    violation_repo.exists_by_user_and_reason.return_value = False

    job = CheckEvaluationDeadlineJobUseCase(
        meeting_repo, eval_repo, overall_repo, violation_repo
    )
    res = await job.execute()

    assert res["trainee_violations_created"] == 1
    violation_repo.save.assert_called_once()
    saved_violation = violation_repo.save.call_args[0][0]
    assert saved_violation.user_id == 21


def test_meeting_evaluation_scanner_filters_by_attendance_status():
    """MeetingEvaluationTaskScanner chỉ nhắc học viên CHECKED_IN / CHECKED_OUT, bỏ qua NOT_CHECKED_IN."""
    from app.reminder.application.scanners.meeting_evaluation_scanner import (
        MeetingEvaluationTaskScanner,
    )

    now = datetime(2026, 10, 21, 16, 0, 0, tzinfo=UTC)
    start_time = now - timedelta(hours=4)
    end_time = now - timedelta(hours=2)  # deadline is end_time + 24h -> 22h left -> OFFSET_1D

    trainer = MeetingParticipant(
        id=10,
        user_id=10,
        meeting_id=1,
        role=ParticipantRole.TRAINER,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )
    trainee_not_checked_in = MeetingParticipant(
        id=1,
        user_id=20,
        meeting_id=1,
        role=ParticipantRole.TRAINEE,
        attendance_status=AttendanceStatus.NOT_CHECKED_IN,
        punctuality_status=PunctualityStatus.PENDING,
    )
    trainee_checked_out = MeetingParticipant(
        id=2,
        user_id=21,
        meeting_id=1,
        role=ParticipantRole.TRAINEE,
        attendance_status=AttendanceStatus.CHECKED_OUT,
        punctuality_status=PunctualityStatus.LATE_UNEXCUSED,
    )

    meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=start_time,
        end_time=end_time,
        enable_evaluation=True,
        created_by=10,
        participants=[trainer, trainee_not_checked_in, trainee_checked_out],
    )

    meeting_repo = MagicMock()
    meeting_repo.get_all_with_participants.return_value = [meeting]
    eval_repo = MagicMock()
    eval_repo.count_evaluations_by_reviewer.return_value = 0
    overall_repo = MagicMock()
    overall_repo.exists_for_meeting.return_value = True

    scanner = MeetingEvaluationTaskScanner(meeting_repo, eval_repo, overall_repo)
    candidates = scanner.scan_pending_tasks(now=now)

    assert len(candidates) == 1
    assert candidates[0].user_id == 21


@pytest.mark.asyncio
async def test_submit_trainee_evaluation_blocks_not_checked_in_trainee():
    """Học viên chưa điểm danh thực tế (NOT_CHECKED_IN) không được phép gửi đánh giá Trainer."""
    meeting_repo = MagicMock()
    eval_repo = MagicMock()

    mock_meeting = Meeting(
        id=1,
        title="Python 101",
        start_time=datetime.now(UTC) - timedelta(hours=3),
        end_time=datetime.now(UTC) - timedelta(hours=1),
        enable_evaluation=True,
        created_by=10,
        participants=[
            MeetingParticipant(user_id=10, role=ParticipantRole.TRAINER),
            MeetingParticipant(
                user_id=20,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                punctuality_status=PunctualityStatus.PENDING,
            ),
        ],
    )
    meeting_repo.get_by_id.return_value = mock_meeting

    use_case = SubmitTraineeEvaluationUseCase(meeting_repo, eval_repo)
    with pytest.raises(BadRequestException) as exc_info:
        await use_case.execute(
            meeting_id=1,
            reviewer_id=20,
            target_user_id=10,
            scores_data=[{"criteria_code": "CONTENT_QUALITY", "score": 5}],
        )

    assert "đã tham gia buổi học thực tế" in str(exc_info.value)


@pytest.mark.asyncio
async def test_check_evaluation_deadline_uses_24h_bound_and_9d_window():
    """Kiểm tra use case gọi repo với đúng bounds: start_bound = now - 9 ngày, end_bound = now - 24h."""
    from app.meeting.application.check_evaluation_deadline_job_use_case import (
        CheckEvaluationDeadlineJobUseCase,
    )

    from app.meeting.domain.constants import (
        MEETING_EVALUATION_DEADLINE_HOURS,
        MEETING_EVALUATION_SCAN_WINDOW_DAYS,
    )

    meeting_repo = MagicMock()
    eval_repo = MagicMock()
    overall_eval_repo = MagicMock()
    overall_eval_repo.get_by_meeting_id.return_value = None
    overall_repo = MagicMock()
    violation_repo = MagicMock()

    meeting_repo.get_meetings_for_evaluation_deadline_check.return_value = []

    job = CheckEvaluationDeadlineJobUseCase(
        meeting_repo, eval_repo, overall_repo, violation_repo
    )
    res = await job.execute()

    assert res["meetings_scanned"] == 0
    meeting_repo.get_meetings_for_evaluation_deadline_check.assert_called_once()
    called_kwargs = (
        meeting_repo.get_meetings_for_evaluation_deadline_check.call_args.kwargs
    )
    start_bound = called_kwargs["start_bound"]
    end_bound = called_kwargs["end_bound"]

    now = datetime.now(UTC)
    # Check start_bound is roughly now - 9 days
    diff_start = (now - start_bound).total_seconds() / 86400
    assert abs(diff_start - MEETING_EVALUATION_SCAN_WINDOW_DAYS) < 0.1

    # Check end_bound is roughly now - 24 hours
    diff_end = (now - end_bound).total_seconds() / 3600
    assert abs(diff_end - MEETING_EVALUATION_DEADLINE_HOURS) < 0.1


@pytest.mark.asyncio
async def test_check_meeting_evaluation_permission_creator_success():
    from app.core.principal import AuthPrincipal, PrincipalType
    from app.meeting.controller import check_meeting_evaluation_permission

    # User 10 là người tạo cuộc họp, không có role admin
    non_admin_creator = AuthPrincipal(
        actor_id=10,
        actor_type=PrincipalType.USER,
        name="Trainer User",
        email="trainer@dut.udn.vn",
        role_names=["member"],
        permissions=set(),
    )

    uc = MagicMock()
    uc.get_by_id.return_value = Meeting(
        id=105,
        title="AI Workshop",
        start_time=datetime.now(UTC) - timedelta(hours=2),
        end_time=datetime.now(UTC) - timedelta(hours=1),
        enable_evaluation=True,
        created_by=10,
    )

    # Không raise exception
    func = getattr(
        check_meeting_evaluation_permission,
        "__dishka_orig_func__",
        check_meeting_evaluation_permission,
    )
    await func(
        meeting_id=105,
        current_user=non_admin_creator,
        uc=uc,
    )


@pytest.mark.asyncio
async def test_check_meeting_evaluation_permission_unauthorized():
    from app.core.principal import AuthPrincipal, PrincipalType
    from app.meeting.controller import check_meeting_evaluation_permission

    # User 99 không phải admin, không phải người tạo
    unauthorized_user = AuthPrincipal(
        actor_id=99,
        actor_type=PrincipalType.USER,
        name="Trainee User",
        email="trainee@dut.udn.vn",
        role_names=["member"],
        permissions=set(),
    )

    uc = MagicMock()
    uc.get_by_id.return_value = Meeting(
        id=105,
        title="AI Workshop",
        start_time=datetime.now(UTC) - timedelta(hours=2),
        end_time=datetime.now(UTC) - timedelta(hours=1),
        enable_evaluation=True,
        created_by=10,
    )

    func = getattr(
        check_meeting_evaluation_permission,
        "__dishka_orig_func__",
        check_meeting_evaluation_permission,
    )
    with pytest.raises(BadRequestException) as exc_info:
        await func(
            meeting_id=105,
            current_user=unauthorized_user,
            uc=uc,
        )
    assert exc_info.value.status_code == 403
