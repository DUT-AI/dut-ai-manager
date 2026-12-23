"""
Unit tests for CheckOverdueHomeworkCommandHandler running on In-Memory Fake
Repositories (Zero-Mock). Verifies overdue detection, multi-exercise progress,
per-assignee independent deadlines, and resubmission-after-deadline fairness.

Events are no longer pushed through a direct event bus: the handler records
``HomeworkOverdueDetectedEvent`` on the Homework aggregate
(``Homework.record_overdue_detected``) and flushes it via ``uow.track``; the
shared ``FakeAsyncUnitOfWork`` captures those events for assertions.
"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.homework.application import CheckOverdueHomeworkCommandHandler
from app.homework.contracts import HomeworkOverdueDetectedEvent
from app.homework.domain.constants import HOMEWORK_VIOLATION_CHECK_DELAY_DAYS
from app.homework.domain.entity import CodingHomeworkSubmission, Homework
from app.homework.domain.value_objects import AssigneeUserInfo
from app.homework.infrastructure.in_memory import (
    InMemoryHomeworkAssigneeRepository,
    InMemoryHomeworkExerciseRepository,
    InMemoryHomeworkRepository,
    InMemoryHomeworkSubmissionRepository,
)
from tests.fixtures.async_uow import FakeAsyncUnitOfWork
from tests.fixtures.homework_fixtures import make_exercise


@pytest.mark.asyncio
async def test_check_overdue_homework_records_event_for_unsubmitted_user(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_uow: FakeAsyncUnitOfWork,
):
    """User 101 nộp đúng hạn -> không phạt; User 102 chưa nộp -> phạt."""
    deadline_dt = datetime(2026, 9, 25, 23, 59, 59, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))

    hw = await in_memory_homework_repo.save(
        Homework(
            id=1,
            title="Bài tập Python OOP",
            slug="python-oop",
            requires_coding=True,
            requires_game=False,
        )
    )
    in_memory_assignee_repo.set_homework_info(
        1,
        title=hw.title,
        requires_coding=True,
        requires_game=False,
        slug="python-oop",
    )
    in_memory_assignee_repo.set_assignees(
        1,
        [
            AssigneeUserInfo(
                user_id=101, name="User 101", avatar_url=None, deadline=deadline_dt
            ),
            AssigneeUserInfo(
                user_id=102, name="User 102", avatar_url=None, deadline=deadline_dt
            ),
        ],
        default_deadline=deadline_dt,
    )
    await in_memory_exercise_repo.sync_exercises(
        1, [make_exercise(1, "default", "Default Ex", 1)]
    )
    await in_memory_submission_repo.add_submission(
        CodingHomeworkSubmission.create_coding(
            homework_id=1,
            user_id=101,
            exercise_id="default",
            submitted_at=datetime(
                2026, 9, 25, 20, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")
            ),
            is_passed=True,
        )
    )

    handler = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=fake_uow,
    )

    count = await handler.execute(target_date=date(2026, 9, 25))
    # execute() trả số lượt trễ hạn thực sự bị phát hiện (chỉ user 102 vi phạm).
    assert count == 1
    overdue_events = fake_uow.events_of(HomeworkOverdueDetectedEvent)
    assert len(overdue_events) == 1
    assert overdue_events[0].user_id == 102
    assert overdue_events[0].homework_id == 1


@pytest.mark.asyncio
async def test_check_overdue_multi_exercise_partial_submission_flags_overdue(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_uow: FakeAsyncUnitOfWork,
):
    """Học viên chỉ nộp 1/2 bài tập con chính thức bị tính là quá hạn bài tập coding."""
    deadline_dt = datetime(2026, 10, 1, 23, 59, 59, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))

    await in_memory_homework_repo.save(
        Homework(
            id=2,
            title="Lesson 2: Multitask",
            slug="lesson-2-multitask",
            requires_coding=True,
            requires_game=False,
        )
    )
    in_memory_assignee_repo.set_homework_info(
        2,
        title="Lesson 2: Multitask",
        requires_coding=True,
        requires_game=False,
        slug="lesson-2-multitask",
    )
    in_memory_assignee_repo.set_assignees(
        2,
        [
            AssigneeUserInfo(
                user_id=201, name="User 201", avatar_url=None, deadline=deadline_dt
            )
        ],
        default_deadline=deadline_dt,
    )
    await in_memory_exercise_repo.sync_exercises(
        2, [make_exercise(2, "ex-1", "Ex 1", 1), make_exercise(2, "ex-2", "Ex 2", 2)]
    )

    await in_memory_submission_repo.add_submission(
        CodingHomeworkSubmission.create_coding(
            homework_id=2,
            user_id=201,
            exercise_id="ex-1",
            submitted_at=datetime(2026, 10, 1, 10, 0, tzinfo=UTC),
            is_passed=True,
        )
    )

    handler = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=fake_uow,
    )

    count = await handler.execute(target_date=date(2026, 10, 1))
    assert count == 1
    events = fake_uow.events_of(HomeworkOverdueDetectedEvent)
    assert len(events) == 1
    assert events[0].user_id == 201
    assert events[0].homework_id == 2
    assert events[0].title == "Lesson 2: Multitask"
    assert events[0].deadline_at == deadline_dt


@pytest.mark.asyncio
async def test_check_overdue_resubmit_after_deadline_does_not_penalize_on_time_student(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_uow: FakeAsyncUnitOfWork,
):
    """US5: Học viên nộp đạt đủ 2/2 bài TRƯỚC hạn, sau hạn nộp lại cải thiện/trượt -> KHÔNG bị phạt."""
    deadline_dt = datetime(2026, 10, 1, 23, 59, 59, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))

    await in_memory_homework_repo.save(
        Homework(
            id=3,
            title="Lesson 3: Multitask Complete",
            slug="lesson-3-multitask",
            requires_coding=True,
            requires_game=False,
        )
    )
    in_memory_assignee_repo.set_homework_info(
        3,
        title="Lesson 3: Multitask Complete",
        requires_coding=True,
        requires_game=False,
        slug="lesson-3-multitask",
    )
    in_memory_assignee_repo.set_assignees(
        3,
        [
            AssigneeUserInfo(
                user_id=301, name="User 301", avatar_url=None, deadline=deadline_dt
            )
        ],
        default_deadline=deadline_dt,
    )
    await in_memory_exercise_repo.sync_exercises(
        3, [make_exercise(3, "ex-1", "Ex 1", 1), make_exercise(3, "ex-2", "Ex 2", 2)]
    )

    for exercise_id, ext_id, submitted_at, is_passed in (
        (
            "ex-1",
            "sub-1",
            datetime(2026, 10, 1, 20, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")),
            True,
        ),
        (
            "ex-2",
            "sub-2",
            datetime(2026, 10, 1, 21, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")),
            True,
        ),
        # Nộp lại ex-2 sau hạn 5 tiếng
        (
            "ex-2",
            "sub-3",
            datetime(2026, 10, 2, 5, 0, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")),
            False,
        ),
    ):
        await in_memory_submission_repo.add_submission(
            CodingHomeworkSubmission.create_coding(
                homework_id=3,
                user_id=301,
                exercise_id=exercise_id,
                external_submission_id=ext_id,
                submitted_at=submitted_at,
                is_passed=is_passed,
            )
        )

    handler = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=fake_uow,
    )

    count = await handler.execute(target_date=date(2026, 10, 1))
    # Assignment được quét nhưng không vi phạm: count = 0 và không có event nào.
    assert count == 0
    assert fake_uow.events_of(HomeworkOverdueDetectedEvent) == []
    assert fake_uow.tracked == []


@pytest.mark.asyncio
async def test_check_overdue_homework_default_target_date_delays_2_days(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_uow: FakeAsyncUnitOfWork,
):
    """Khi target_date is None, tự động quét đúng ngày (today_vn - HOMEWORK_VIOLATION_CHECK_DELAY_DAYS)."""
    now_vn = datetime.now(UTC).astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
    target_date = now_vn.date() - timedelta(days=HOMEWORK_VIOLATION_CHECK_DELAY_DAYS)
    today_date = now_vn.date()

    target_dl = datetime.combine(
        target_date, datetime.min.time(), tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")
    )
    today_dl = datetime.combine(
        today_date, datetime.min.time(), tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")
    )

    await in_memory_homework_repo.save(
        Homework(
            id=4,
            title="Lesson Delay",
            slug="lesson-delay",
            requires_coding=True,
            requires_game=False,
        )
    )
    in_memory_assignee_repo.set_homework_info(
        4, "Lesson Delay", True, False, "lesson-delay"
    )
    in_memory_assignee_repo.set_assignees(
        4,
        [
            AssigneeUserInfo(
                user_id=401, name="User 401", avatar_url=None, deadline=target_dl
            ),
            AssigneeUserInfo(
                user_id=402, name="User 402", avatar_url=None, deadline=today_dl
            ),
        ],
    )
    in_memory_assignee_repo.set_custom_deadline(4, 401, target_dl)
    in_memory_assignee_repo.set_custom_deadline(4, 402, today_dl)

    handler = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=fake_uow,
    )

    count = await handler.execute()
    assert count == 1
    events = fake_uow.events_of(HomeworkOverdueDetectedEvent)
    assert len(events) == 1
    assert events[0].user_id == 401
    assert events[0].deadline_at == target_dl


@pytest.mark.asyncio
async def test_check_overdue_homework_flags_late_full_submission(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_uow: FakeAsyncUnitOfWork,
):
    """Học viên hoàn thành 100% SAU deadline vẫn tạo vi phạm (event chứa title + deadline_at)."""
    deadline_dt = datetime(
        2026, 10, 25, 23, 59, 59, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")
    )

    await in_memory_homework_repo.save(
        Homework(
            id=10,
            title="Bài tập SQL",
            slug="sql-basics",
            requires_coding=True,
            requires_game=False,
        )
    )
    in_memory_assignee_repo.set_homework_info(
        10, "Bài tập SQL", True, False, "sql-basics"
    )
    in_memory_assignee_repo.set_assignees(
        10,
        [
            AssigneeUserInfo(
                user_id=501, name="User 501", avatar_url=None, deadline=deadline_dt
            )
        ],
        default_deadline=deadline_dt,
    )
    await in_memory_exercise_repo.sync_exercises(
        10, [make_exercise(10, "ex-sql", "SQL 1", 1)]
    )
    await in_memory_submission_repo.add_submission(
        CodingHomeworkSubmission.create_coding(
            homework_id=10,
            user_id=501,
            exercise_id="ex-sql",
            submitted_at=datetime(2026, 10, 26, 1, 0, tzinfo=UTC),
            is_passed=True,
        )
    )

    handler = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=fake_uow,
    )

    count = await handler.execute(target_date=date(2026, 10, 25))
    assert count == 1
    events = fake_uow.events_of(HomeworkOverdueDetectedEvent)
    assert len(events) == 1
    assert events[0].user_id == 501
    assert events[0].homework_id == 10
    assert events[0].title == "Bài tập SQL"
    assert events[0].deadline_at == deadline_dt


@pytest.mark.asyncio
async def test_check_overdue_homework_per_assignee_independent_deadlines(
    in_memory_homework_repo: InMemoryHomeworkRepository,
    in_memory_submission_repo: InMemoryHomeworkSubmissionRepository,
    in_memory_assignee_repo: InMemoryHomeworkAssigneeRepository,
    in_memory_exercise_repo: InMemoryHomeworkExerciseRepository,
    fake_uow: FakeAsyncUnitOfWork,
):
    """Hai học viên cùng một bài tập có deadline khác nhau được quét hoàn toàn độc lập."""
    dl_a = datetime(2026, 11, 10, 23, 59, 59, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
    dl_b = datetime(2026, 11, 14, 23, 59, 59, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))

    await in_memory_homework_repo.save(
        Homework(
            id=1,
            title="Python Lesson",
            slug="python-lesson",
            requires_coding=True,
            requires_game=False,
        )
    )
    in_memory_assignee_repo.set_homework_info(
        1, "Python Lesson", True, False, "python-lesson"
    )
    in_memory_assignee_repo.set_assignees(
        1,
        [
            AssigneeUserInfo(
                user_id=10, name="User 10", avatar_url=None, deadline=dl_a
            ),
            AssigneeUserInfo(
                user_id=20, name="User 20", avatar_url=None, deadline=dl_b
            ),
        ],
    )
    in_memory_assignee_repo.set_custom_deadline(1, 10, dl_a)
    in_memory_assignee_repo.set_custom_deadline(1, 20, dl_b)

    handler = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=fake_uow,
    )

    count_10 = await handler.execute(target_date=date(2026, 11, 10))
    assert count_10 == 1
    event_a = fake_uow.events_of(HomeworkOverdueDetectedEvent)[-1]
    assert event_a.user_id == 10
    assert event_a.deadline_at == dl_a

    # Quét ngày 14/11 chạy độc lập với UoW mới -> chỉ vi phạm của user 20 được ghi thêm.
    second_uow = FakeAsyncUnitOfWork()
    handler_second_scan = CheckOverdueHomeworkCommandHandler(
        homework_repo=in_memory_homework_repo,
        submission_repo=in_memory_submission_repo,
        assignee_repo=in_memory_assignee_repo,
        exercise_repo=in_memory_exercise_repo,
        uow=second_uow,
    )
    count_14 = await handler_second_scan.execute(target_date=date(2026, 11, 14))
    assert count_14 == 1
    event_b = second_uow.events_of(HomeworkOverdueDetectedEvent)[-1]
    assert event_b.user_id == 20
    assert event_b.deadline_at == dl_b
