"""US3: duty lifecycle, DutyQueryPort and meeting-driven outbox consumers."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from worker_app.container import build_container

from app.core.principal import AuthPrincipal, PrincipalType
from app.duty.application.commands import (
    ApproveDutyCommandHandler,
    CreateDutyCommandHandler,
    RejectDutyCommandHandler,
    SubmitDutyEvidenceCommandHandler,
)
from app.duty.application.dtos import (
    DutyCreate,
    EvidenceUpload,
    SubmitDutyEvidenceCommand,
)
from app.duty.application.ports import DutyRepositoryPort
from app.duty.contracts import DutyQueryPort
from app.meeting.application.commands import UpdateMeetingCommandHandler
from app.meeting.contracts import MeetingEnrollmentPort, MeetingQueryPort
from app.meeting.schemas import MeetingUpdate
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.outbox_model import OutboxEventModel
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort
from tests.integration.helpers import (
    drain_outbox,
    seed_meeting,
    seed_team,
    seed_user,
)

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


class _FakeEvidenceStorage:
    async def upload_file(
        self, *, data: bytes, object_name: str, content_type: str
    ) -> str:
        return f"https://minio.test/{object_name}"


def _admin_actor(admin_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=admin_id,
        actor_type=PrincipalType.USER,
        name="Duty Admin",
        role_names=["admin"],
        is_superuser=True,
    )


def _member_actor(user_id: int) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=user_id,
        actor_type=PrincipalType.USER,
        name=f"Member {user_id}",
        role_names=["teammate"],
    )


def test_duty_evidence_approval_rejection_and_query_port(
    isolated_database, sync_session_factory
) -> None:
    member_id = seed_user(sync_session_factory, name="Duty Member")
    admin_id = seed_user(sync_session_factory, name="Duty Admin")
    team_id = seed_team(
        sync_session_factory, name="Team Alpha", member_ids=(member_id,)
    )
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Duty Meeting",
        start_time=now + timedelta(days=3),
        end_time=now + timedelta(days=3, hours=2),
    )
    duty_date = now.astimezone(_VN_TZ).date() + timedelta(days=1)

    async def _lifecycle():
        container = await build_container()
        try:
            async with container() as scope:
                create_handler = await scope.get(CreateDutyCommandHandler)
                first = await create_handler.execute(
                    DutyCreate(
                        duty_date=duty_date,
                        team_ids=[team_id],
                        meeting_id=meeting_id,
                        responsible_ids=[member_id],
                        note="First duty",
                    )
                )
                second = await create_handler.execute(
                    DutyCreate(
                        duty_date=duty_date,
                        team_ids=[team_id],
                        meeting_id=meeting_id,
                        responsible_ids=[member_id],
                        note="Second duty",
                    )
                )

            async with container() as scope:
                repository = await scope.get(DutyRepositoryPort)
                uow = await scope.get(AsyncUnitOfWork)
                team_query = await scope.get(TeamQueryPort)
                user_query = await scope.get(UserQueryPort)
                meeting_query = await scope.get(MeetingQueryPort)
                submit_handler = SubmitDutyEvidenceCommandHandler(
                    repository,
                    _FakeEvidenceStorage(),
                    uow,
                    team_query,
                    user_query,
                    meeting_query,
                )
                approve_handler = await scope.get(ApproveDutyCommandHandler)
                reject_handler = await scope.get(RejectDutyCommandHandler)
                actor = _member_actor(member_id)
                admin = _admin_actor(admin_id)
                submitted_first = await submit_handler.execute(
                    first.id,
                    SubmitDutyEvidenceCommand(
                        evidence=[
                            EvidenceUpload(
                                filename="first.jpg",
                                content=b"fake-image",
                                content_type="image/jpeg",
                            )
                        ],
                        note="Completed first duty",
                    ),
                    actor,
                )
                submitted_second = await submit_handler.execute(
                    second.id,
                    SubmitDutyEvidenceCommand(
                        evidence=[
                            EvidenceUpload(
                                filename="second.jpg",
                                content=b"fake-image",
                                content_type="image/jpeg",
                            )
                        ],
                        note="Completed second duty",
                    ),
                    actor,
                )
                approved = await approve_handler.execute(first.id, admin)
                rejected = await reject_handler.execute(
                    second.id, "Thiếu ảnh minh chứng", admin
                )

            async with container() as scope:
                query_port = await scope.get(DutyQueryPort)
                active = await query_port.get_active_duties_by_meeting(
                    meeting_id
                )
                mine = await query_port.list_duties_for_actor(
                    _member_actor(member_id)
                )
                all_duties = await query_port.list_duties_for_actor(
                    _admin_actor(admin_id)
                )
            return (
                first,
                second,
                submitted_first,
                submitted_second,
                approved,
                rejected,
                active,
                mine,
                all_duties,
            )
        finally:
            await container.close()

    (
        first,
        second,
        submitted_first,
        submitted_second,
        approved,
        rejected,
        active,
        mine,
        all_duties,
    ) = asyncio.run(_lifecycle())

    assert submitted_first.status == "AWAITING_APPROVAL"
    assert submitted_first.evidence_image_urls
    assert submitted_first.evidence_image_urls[0].startswith(
        "https://minio.test/duties/"
    )
    assert submitted_second.status == "AWAITING_APPROVAL"
    assert approved.status == "COMPLETED"
    assert approved.approved_by == admin_id
    assert rejected.status == "REJECTED"
    assert rejected.rejection_reason == "Thiếu ảnh minh chứng"

    active_ids = {summary.id for summary in active}
    assert active_ids == {first.id, second.id}
    for summary in active:
        assert summary.team_names == ("Team Alpha",)
        assert summary.responsible_user_ids == (member_id,)
    assert {summary.id for summary in mine} == {first.id, second.id}
    assert {summary.id for summary in all_duties} == {first.id, second.id}

    with sync_session_factory() as session:
        evidence_events = session.scalar(
            select(func.count())
            .select_from(OutboxEventModel)
            .where(
                OutboxEventModel.event_type
                == "duty.evidence_submitted.v1"
            )
        )
    assert evidence_events == 2


def test_meeting_enrollment_and_schedule_outbox_sync_duties(
    isolated_database, sync_session_factory
) -> None:
    enrolled_user = seed_user(
        sync_session_factory,
        name="Outbox Trainee",
        email="outbox.trainee@example.com",
    )
    team_id = seed_team(
        sync_session_factory, name="Outbox Team", member_ids=(enrolled_user,)
    )
    now = datetime.now(UTC)
    meeting_id = seed_meeting(
        sync_session_factory,
        title="Outbox Meeting",
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )
    duty_date = now.astimezone(_VN_TZ).date() + timedelta(days=4)

    async def _prepare():
        container = await build_container()
        try:
            async with container() as scope:
                create_handler = await scope.get(CreateDutyCommandHandler)
                duty = await create_handler.execute(
                    DutyCreate(
                        duty_date=duty_date,
                        team_ids=[team_id],
                        meeting_id=meeting_id,
                        responsible_ids=[enrolled_user],
                    )
                )
            async with container() as scope:
                enrollment_port = await scope.get(MeetingEnrollmentPort)
                await enrollment_port.enroll_trainee(
                    meeting_id,
                    enrolled_user,
                    _member_actor(enrolled_user),
                )
            return duty
        finally:
            await container.close()

    duty = asyncio.run(_prepare())
    processed = drain_outbox()
    assert processed >= 2

    with sync_session_factory() as session:
        event_statuses = {
            event_type: list(
                session.scalars(
                    select(OutboxEventModel.status).where(
                        OutboxEventModel.event_type == event_type
                    )
                ).all()
            )
            for event_type in (
                "duty.scheduled.v1",
                "meeting.trainee_enrolled.v1",
            )
        }
        assert event_statuses["duty.scheduled.v1"] == ["COMPLETED"]
        assert event_statuses["meeting.trainee_enrolled.v1"] == [
            "COMPLETED"
        ]

        rows = session.execute(
            text(
                "SELECT title, category, content FROM notifications "
                "WHERE user_id = :uid ORDER BY id ASC"
            ),
            {"uid": enrolled_user},
        ).all()
    titles = [row.title for row in rows]
    assert titles.count("Lịch trực nhật mới") == 1
    assert titles.count("Bạn được phân công trực nhật phòng Lab") == 1
    assert all(row.category == "duty" for row in rows)

    # Replaying the enrollment event must not create a duplicate notification.
    with sync_session_factory() as session:
        session.execute(
            text(
                "UPDATE outbox_events SET status = 'PENDING', "
                "processed_at = NULL, retry_count = 0, last_error = NULL "
                "WHERE event_type = 'meeting.trainee_enrolled.v1'"
            )
        )
        session.commit()
    drain_outbox()
    with sync_session_factory() as session:
        rows = session.execute(
            text(
                "SELECT title FROM notifications WHERE user_id = :uid"
            ),
            {"uid": enrolled_user},
        ).all()
    titles = [row.title for row in rows]
    assert titles.count("Bạn được phân công trực nhật phòng Lab") == 1

    # Meeting schedule update flows through outbox to reschedule linked duty.
    new_start = datetime(2026, 12, 20, 2, 0, tzinfo=UTC)
    new_end = datetime(2026, 12, 20, 4, 0, tzinfo=UTC)

    async def _update_schedule():
        container = await build_container()
        try:
            async with container() as scope:
                update_handler = await scope.get(
                    UpdateMeetingCommandHandler
                )
                await update_handler.execute(
                    meeting_id,
                    MeetingUpdate(
                        title="Outbox Meeting Rescheduled",
                        start_time=new_start,
                        end_time=new_end,
                    ),
                )
        finally:
            await container.close()

    asyncio.run(_update_schedule())
    drain_outbox()

    with sync_session_factory() as session:
        duty_row = session.execute(
            text(
                "SELECT duty_date, start_time, end_time FROM cleaning_duties "
                "WHERE id = :duty_id"
            ),
            {"duty_id": duty.id},
        ).one()
        assert duty_row.duty_date == date(2026, 12, 20)
        assert duty_row.start_time == time(9, 0)
        assert duty_row.end_time == time(11, 0)

        rows = session.execute(
            text(
                "SELECT title FROM notifications WHERE user_id = :uid"
            ),
            {"uid": enrolled_user},
        ).all()
        titles = [row.title for row in rows]
        assert titles.count("Lịch trực nhật đã được cập nhật") == 1
        assert titles.count("Lịch trực nhật mới") == 1
