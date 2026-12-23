"""Comprehensive authorization & anonymity tests for the ``meeting`` domain.

Covers the complete locked permission matrix across:
1. Domain policy (``MeetingAuthorizationPolicy``) for all 6 actor personas.
2. HTTP route-level RBAC + ownership guards across ``meeting_controller``,
   ``attendance_controller``, and ``evaluation_controller``.
3. Strict anonymity (``is_anonymous=True``): nobody — not even Superuser or
   Admin with ``meeting:manage`` — may ever see ``reviewer_id`` or ``reviewer``
   in evaluation summaries.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.testclient import TestClient

from app.core.deps import get_current_principal
from app.core.permissions import MeetingPermission
from app.core.principal import AuthPrincipal, PrincipalType
from app.meeting.application.commands import (
    BatchCheckInCommandHandler,
    CheckInWithCardCommandHandler,
    CheckOutCommandHandler,
    CreateMeetingCommandHandler,
    DeleteMeetingCommandHandler,
    SubmitMeetingOverallEvaluationCommandHandler,
    SubmitTraineeEvaluationCommandHandler,
    UpdateMeetingCommandHandler,
    UpdateParticipantStatusCommandHandler,
)
from app.meeting.application.ports import (
    MeetingEvaluationRepositoryPort,
    MeetingOverallEvaluationRepositoryPort,
    MeetingRepositoryPort,
)
from app.meeting.application.queries import (
    GetMeetingByIdQueryHandler,
    GetMeetingEvaluationSummaryQueryHandler,
    GetMeetingOverallEvaluationQueryHandler,
    GetMySubmittedEvaluationQueryHandler,
    ListMeetingsQueryHandler,
)
from app.meeting.controller import router as meeting_router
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
    EvaluationType,
    ParticipantRole,
    PunctualityStatus,
)
from app.meeting.schemas import (
    MeetingDetailResponse,
    MeetingResponse,
    ParticipantResponse,
)
from app.shared.domain.exceptions import (
    AuthenticationRequiredError,
    DomainError,
    get_http_status_for_domain_error,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort, UserSummaryDto

# ---------------------------------------------------------------------------
# Fixtures & Helpers
# ---------------------------------------------------------------------------

CREATOR_ID = 100
TRAINER_ID = 200
TRAINEE_CHECKED_IN_ID = 300
TRAINEE_NOT_CHECKED_IN_ID = 301
OUTSIDER_ID = 400
MANAGER_ID = 500
SUPERUSER_ID = 1


def _principal(
    actor_id: int,
    *,
    is_superuser: bool = False,
    permissions: set[str] | frozenset[str] = frozenset(),
) -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=actor_id,
        actor_type=PrincipalType.USER,
        name=f"User {actor_id}",
        email=f"user{actor_id}@dut.udn.vn",
        is_superuser=is_superuser,
        role_names=["admin" if is_superuser else "member"],
        permissions=frozenset(permissions),
    )


def _sample_meeting(*, enable_evaluation: bool = True) -> Meeting:
    now = datetime.now(UTC)
    return Meeting(
        id=1,
        title="AI Architecture Review",
        start_time=now - timedelta(hours=3),
        end_time=now - timedelta(hours=1),
        enable_evaluation=enable_evaluation,
        created_by=CREATOR_ID,
        participants=[
            MeetingParticipant(
                id=1,
                user_id=TRAINER_ID,
                role=ParticipantRole.TRAINER,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
            MeetingParticipant(
                id=2,
                user_id=TRAINEE_CHECKED_IN_ID,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
            ),
            MeetingParticipant(
                id=3,
                user_id=TRAINEE_NOT_CHECKED_IN_ID,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                punctuality_status=PunctualityStatus.PENDING,
            ),
        ],
    )


def _meeting_response() -> MeetingResponse:
    now = datetime.now(UTC)
    return MeetingResponse(
        id=1,
        title="AI Architecture Review",
        start_time=now - timedelta(hours=3),
        end_time=now - timedelta(hours=1),
        require_check_in=True,
        created_by=CREATOR_ID,
        enable_evaluation=True,
        created_at=now,
        updated_at=now,
    )


def _meeting_detail_response() -> MeetingDetailResponse:
    now = datetime.now(UTC)
    return MeetingDetailResponse(
        id=1,
        title="AI Architecture Review",
        start_time=now - timedelta(hours=3),
        end_time=now - timedelta(hours=1),
        require_check_in=True,
        created_by=CREATOR_ID,
        enable_evaluation=True,
        created_at=now,
        updated_at=now,
    )


def _participant_response(user_id: int = TRAINEE_NOT_CHECKED_IN_ID) -> ParticipantResponse:
    return ParticipantResponse(
        id=3,
        user_id=user_id,
        role=ParticipantRole.TRAINEE,
        attendance_status=AttendanceStatus.CHECKED_IN,
        punctuality_status=PunctualityStatus.ON_TIME,
    )


class _StubMeetingProvider(Provider):
    """Wires real authorization/evaluation handlers + mocked CRUD handlers."""

    def __init__(
        self,
        meeting: Meeting,
        uow: AsyncUnitOfWork,
        evaluations: list[MeetingEvaluation] | None = None,
        overall_eval: MeetingOverallEvaluation | None = None,
    ) -> None:
        super().__init__()
        self.meeting = meeting
        self.uow = uow

        self.meeting_repo = AsyncMock(spec=MeetingRepositoryPort)
        self.meeting_repo.get_by_id.return_value = meeting

        self.evaluation_repo = AsyncMock(spec=MeetingEvaluationRepositoryPort)
        self.evaluation_repo.get_by_meeting.return_value = list(evaluations or [])
        self.evaluation_repo.get_by_meeting_and_users.return_value = None
        self.evaluation_repo.save.side_effect = lambda e: e

        self.overall_eval_repo = AsyncMock(spec=MeetingOverallEvaluationRepositoryPort)
        self.overall_eval_repo.get_by_meeting_id.return_value = overall_eval
        self.overall_eval_repo.save.side_effect = lambda e: e

        self.user_query = AsyncMock(spec=UserQueryPort)
        self.user_query.get_summaries_by_ids.side_effect = lambda ids: {
            uid: UserSummaryDto(
                id=uid,
                name=f"User #{uid}",
                email=f"u{uid}@dut.udn.vn",
                avatar_url=None,
                timezone="Asia/Ho_Chi_Minh",
                is_active=True,
            )
            for uid in ids
        }

        self.create_handler = AsyncMock(spec=CreateMeetingCommandHandler)
        self.create_handler.execute.return_value = _meeting_response()

        self.list_handler = AsyncMock(spec=ListMeetingsQueryHandler)
        self.list_handler.execute.return_value = ([_meeting_response()], 1)

        self.get_handler = AsyncMock(spec=GetMeetingByIdQueryHandler)
        self.get_handler.execute.return_value = _meeting_detail_response()

        self.update_handler = AsyncMock(spec=UpdateMeetingCommandHandler)
        self.update_handler.execute.return_value = _meeting_response()

        self.delete_handler = AsyncMock(spec=DeleteMeetingCommandHandler)
        self.delete_handler.execute.return_value = True

        self.update_status_handler = AsyncMock(spec=UpdateParticipantStatusCommandHandler)
        self.update_status_handler.execute.return_value = _participant_response()

        self.batch_checkin_handler = AsyncMock(spec=BatchCheckInCommandHandler)
        self.batch_checkin_handler.execute.return_value = [_participant_response()]

        self.card_checkin_handler = AsyncMock(spec=CheckInWithCardCommandHandler)
        self.card_checkin_handler.execute.return_value = ("OK", b"RIFF....")

        self.checkout_handler = AsyncMock(spec=CheckOutCommandHandler)
        self.checkout_handler.execute.return_value = [_participant_response()]

    @provide(scope=Scope.REQUEST)
    def provide_meeting_repo(self) -> MeetingRepositoryPort:
        return self.meeting_repo

    @provide(scope=Scope.REQUEST)
    def provide_create(self) -> CreateMeetingCommandHandler:
        return self.create_handler

    @provide(scope=Scope.REQUEST)
    def provide_list(self) -> ListMeetingsQueryHandler:
        return self.list_handler

    @provide(scope=Scope.REQUEST)
    def provide_get(self) -> GetMeetingByIdQueryHandler:
        return self.get_handler

    @provide(scope=Scope.REQUEST)
    def provide_update(self) -> UpdateMeetingCommandHandler:
        return self.update_handler

    @provide(scope=Scope.REQUEST)
    def provide_delete(self) -> DeleteMeetingCommandHandler:
        return self.delete_handler

    @provide(scope=Scope.REQUEST)
    def provide_update_status(self) -> UpdateParticipantStatusCommandHandler:
        return self.update_status_handler

    @provide(scope=Scope.REQUEST)
    def provide_batch_checkin(self) -> BatchCheckInCommandHandler:
        return self.batch_checkin_handler

    @provide(scope=Scope.REQUEST)
    def provide_card_checkin(self) -> CheckInWithCardCommandHandler:
        return self.card_checkin_handler

    @provide(scope=Scope.REQUEST)
    def provide_checkout(self) -> CheckOutCommandHandler:
        return self.checkout_handler

    # Real evaluation handlers to test full end-to-end authorization & anonymity
    @provide(scope=Scope.REQUEST)
    def provide_submit_overall(self) -> SubmitMeetingOverallEvaluationCommandHandler:
        return SubmitMeetingOverallEvaluationCommandHandler(
            self.meeting_repo, self.overall_eval_repo, self.uow, self.user_query
        )

    @provide(scope=Scope.REQUEST)
    def provide_get_overall(self) -> GetMeetingOverallEvaluationQueryHandler:
        return GetMeetingOverallEvaluationQueryHandler(
            self.meeting_repo, self.overall_eval_repo, self.user_query
        )

    @provide(scope=Scope.REQUEST)
    def provide_submit_trainee(self) -> SubmitTraineeEvaluationCommandHandler:
        return SubmitTraineeEvaluationCommandHandler(
            self.meeting_repo, self.evaluation_repo, self.uow, self.user_query
        )

    @provide(scope=Scope.REQUEST)
    def provide_get_summary(self) -> GetMeetingEvaluationSummaryQueryHandler:
        return GetMeetingEvaluationSummaryQueryHandler(
            self.meeting_repo,
            self.evaluation_repo,
            self.overall_eval_repo,
            self.user_query,
        )

    @provide(scope=Scope.REQUEST)
    def provide_get_my_submission(self) -> GetMySubmittedEvaluationQueryHandler:
        return GetMySubmittedEvaluationQueryHandler(
            self.meeting_repo, self.evaluation_repo, self.user_query
        )


def _build_client(
    principal: AuthPrincipal | None,
    provider: _StubMeetingProvider,
) -> TestClient:
    app = FastAPI()

    @app.exception_handler(DomainError)
    async def _handle_domain_error(_request, exc: DomainError):
        return JSONResponse(
            status_code=get_http_status_for_domain_error(exc),
            content={
                "is_success": False,
                "error_code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    container = make_async_container(provider)
    setup_dishka(container, app)
    app.include_router(meeting_router, prefix="/api/v1")

    if principal is None:
        async def _unauth():
            raise AuthenticationRequiredError("Not authenticated")

        app.dependency_overrides[get_current_principal] = _unauth
    else:
        app.dependency_overrides[get_current_principal] = lambda: principal

    return TestClient(app, raise_server_exceptions=False)


# ---------------------------------------------------------------------------
# 1. Domain Policy Matrix (All 6 Personas x All 4 Policy Checks)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    (
        "actor",
        "expect_manage",
        "expect_summary",
        "expect_submit_overall",
        "expect_view_overall",
    ),
    [
        # Superuser (không phải Trainer của buổi này)
        (_principal(SUPERUSER_ID, is_superuser=True), True, True, False, True),
        # Manager có meeting:manage (không phải Trainer của buổi này)
        (
            _principal(MANAGER_ID, permissions={MeetingPermission.MANAGE.value}),
            True,
            True,
            False,
            True,
        ),
        # Người tạo buổi học (không có meeting:manage, không phải Trainer)
        (_principal(CREATOR_ID), True, False, False, False),
        # Trainer được phân công (không phải người tạo, không có meeting:manage)
        (_principal(TRAINER_ID), False, False, True, True),
        # Học viên đã check-in
        (_principal(TRAINEE_CHECKED_IN_ID), False, False, False, False),
        # Người ngoài cuộc họp
        (_principal(OUTSIDER_ID), False, False, False, False),
    ],
)
def test_meeting_authorization_policy_matrix(
    actor,
    expect_manage,
    expect_summary,
    expect_submit_overall,
    expect_view_overall,
):
    meeting = _sample_meeting()
    assert MeetingAuthorizationPolicy.can_manage(actor, meeting) is expect_manage
    assert MeetingAuthorizationPolicy.can_view_evaluation_summary(actor) is expect_summary
    assert (
        MeetingAuthorizationPolicy.can_submit_overall_evaluation(actor, meeting)
        is expect_submit_overall
    )
    assert (
        MeetingAuthorizationPolicy.can_view_overall_evaluation(actor, meeting)
        is expect_view_overall
    )


def test_admin_who_is_also_assigned_trainer_can_submit_overall():
    meeting = _sample_meeting()
    admin_trainer = _principal(TRAINER_ID, is_superuser=True)
    assert MeetingAuthorizationPolicy.can_manage(admin_trainer, meeting) is True
    assert MeetingAuthorizationPolicy.can_view_evaluation_summary(admin_trainer) is True
    assert (
        MeetingAuthorizationPolicy.can_submit_overall_evaluation(admin_trainer, meeting)
        is True
    )


# ---------------------------------------------------------------------------
# 2. HTTP CRUD & Manual Attendance Ownership Guards
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/api/v1/meetings", None),
        ("GET", "/api/v1/meetings/1", None),
        (
            "POST",
            "/api/v1/meetings",
            {
                "title": "New",
                "start_time": datetime.now(UTC).isoformat(),
                "end_time": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            },
        ),
        ("PUT", "/api/v1/meetings/1", {"title": "Updated"}),
        ("DELETE", "/api/v1/meetings/1", None),
        (
            "PUT",
            f"/api/v1/meetings/1/participants/{TRAINEE_NOT_CHECKED_IN_ID}/status",
            {"attendance_status": "CHECKED_IN", "punctuality_status": "ON_TIME"},
        ),
        ("POST", "/api/v1/meetings/1/participants/batch-check-in", {"user_ids": [301]}),
        ("GET", "/api/v1/meetings/1/evaluations/summary", None),
        ("GET", "/api/v1/meetings/1/evaluations/overall", None),
        (
            "POST",
            "/api/v1/meetings/1/evaluations/overall",
            {"scores": [{"criteria_code": "ATTENDANCE_CONDUCT", "score": 5}]},
        ),
        ("GET", "/api/v1/meetings/1/evaluations/my-submission", None),
    ],
)
def test_meeting_endpoints_require_authentication(fake_uow, method, path, payload):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(principal=None, provider=provider) as client:
        response = client.request(method, path, json=payload)
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        # Trainer phụ trách kể cả có meeting:update vẫn bị chặn bởi ownership -> 403
        (
            _principal(TRAINER_ID, permissions={MeetingPermission.UPDATE.value}),
            403,
        ),
        # Người tạo nhưng thiếu quyền meeting:update -> 403
        (_principal(CREATOR_ID, permissions=set()), 403),
        # Người tạo có quyền meeting:update -> 200
        (
            _principal(CREATOR_ID, permissions={MeetingPermission.UPDATE.value}),
            200,
        ),
        # Manager có meeting:update + meeting:manage -> 200
        (
            _principal(
                MANAGER_ID,
                permissions={
                    MeetingPermission.UPDATE.value,
                    MeetingPermission.MANAGE.value,
                },
            ),
            200,
        ),
        # Superuser -> 200
        (_principal(SUPERUSER_ID, is_superuser=True), 200),
        # Học viên / người ngoài -> 403
        (
            _principal(TRAINEE_CHECKED_IN_ID, permissions={MeetingPermission.UPDATE.value}),
            403,
        ),
    ],
)
def test_update_meeting_requires_permission_and_ownership(
    fake_uow, actor, expected_status
):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(actor, provider) as client:
        response = client.put("/api/v1/meetings/1", json={"title": "Renamed"})
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        # Trainer phụ trách kể cả có meeting:delete vẫn bị chặn -> 403
        (
            _principal(TRAINER_ID, permissions={MeetingPermission.DELETE.value}),
            403,
        ),
        (_principal(CREATOR_ID, permissions={MeetingPermission.DELETE.value}), 200),
        (_principal(SUPERUSER_ID, is_superuser=True), 200),
    ],
)
def test_delete_meeting_blocks_assigned_trainer(fake_uow, actor, expected_status):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(actor, provider) as client:
        response = client.delete("/api/v1/meetings/1")
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        (
            "PUT",
            f"/api/v1/meetings/1/participants/{TRAINEE_NOT_CHECKED_IN_ID}/status",
            {"attendance_status": "CHECKED_IN", "punctuality_status": "ON_TIME"},
        ),
        (
            "POST",
            "/api/v1/meetings/1/participants/batch-check-in",
            {"user_ids": [TRAINEE_NOT_CHECKED_IN_ID]},
        ),
        (
            "POST",
            "/api/v1/meetings/1/batch-check-in",
            {"user_ids": [TRAINEE_NOT_CHECKED_IN_ID]},
        ),
    ],
)
@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        # Trainer phụ trách KHÔNG được điểm danh thủ công -> 403
        (_principal(TRAINER_ID), 403),
        # Trainee / Outsider -> 403
        (_principal(TRAINEE_CHECKED_IN_ID), 403),
        (_principal(OUTSIDER_ID), 403),
        # Người tạo buổi học -> 200
        (_principal(CREATOR_ID), 200),
        # Manager có meeting:manage -> 200
        (_principal(MANAGER_ID, permissions={MeetingPermission.MANAGE.value}), 200),
        # Superuser -> 200
        (_principal(SUPERUSER_ID, is_superuser=True), 200),
    ],
)
def test_manual_attendance_and_batch_checkin_permissions(
    fake_uow, method, path, payload, actor, expected_status
):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(actor, provider) as client:
        response = client.request(method, path, json=payload)
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        (_principal(TRAINER_ID), 403),
        (_principal(TRAINEE_CHECKED_IN_ID), 403),
        (_principal(OUTSIDER_ID, permissions={MeetingPermission.CHECK_IN.value}), 200),
        (_principal(SUPERUSER_ID, is_superuser=True), 200),
    ],
)
def test_kiosk_checkin_with_card_requires_checkin_permission(
    fake_uow, actor, expected_status
):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(actor, provider) as client:
        response = client.post(
            "/api/v1/meetings/check-in-with-card",
            json={"card_code": "CARD-001"},
        )
    assert response.status_code == expected_status


# ---------------------------------------------------------------------------
# 3. Evaluation Endpoints Permissions (Overall, Summary, Trainee, My-Submission)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        # Chỉ Trainer được phân công mới được gửi đánh giá tổng quan
        (_principal(TRAINER_ID), 201),
        # Superuser / Manager / Creator không phải Trainer -> 403
        (_principal(SUPERUSER_ID, is_superuser=True), 403),
        (_principal(MANAGER_ID, permissions={MeetingPermission.MANAGE.value}), 403),
        (_principal(CREATOR_ID), 403),
        # Trainee / Outsider -> 403
        (_principal(TRAINEE_CHECKED_IN_ID), 403),
        (_principal(OUTSIDER_ID), 403),
    ],
)
def test_submit_overall_evaluation_strictly_trainer_only(
    fake_uow, actor, expected_status
):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(actor, provider) as client:
        response = client.post(
            "/api/v1/meetings/1/evaluations/overall",
            json={
                "scores": [
                    {"criteria_code": EvaluationCriteriaCode.ATTENDANCE_CONDUCT.value, "score": 5}
                ],
                "general_feedback": "Buổi học tốt",
            },
        )
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        # Trainer phụ trách, Manager và Superuser được xem đánh giá tổng quan
        (_principal(TRAINER_ID), 200),
        (_principal(MANAGER_ID, permissions={MeetingPermission.MANAGE.value}), 200),
        (_principal(SUPERUSER_ID, is_superuser=True), 200),
        # Creator (không phải Trainer), Trainee, Outsider -> 403
        (_principal(CREATOR_ID), 403),
        (_principal(TRAINEE_CHECKED_IN_ID), 403),
        (_principal(OUTSIDER_ID), 403),
    ],
)
def test_get_overall_evaluation_permissions(fake_uow, actor, expected_status):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(actor, provider) as client:
        response = client.get("/api/v1/meetings/1/evaluations/overall")
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        # Chỉ Superuser hoặc meeting:manage mới được xem báo cáo tổng hợp
        (_principal(SUPERUSER_ID, is_superuser=True), 200),
        (_principal(MANAGER_ID, permissions={MeetingPermission.MANAGE.value}), 200),
        # Creator, Trainer, Trainee, Outsider -> 403
        (_principal(CREATOR_ID), 403),
        (_principal(TRAINER_ID), 403),
        (_principal(TRAINEE_CHECKED_IN_ID), 403),
        (_principal(OUTSIDER_ID), 403),
    ],
)
def test_get_evaluation_summary_strictly_admin_or_manage_only(
    fake_uow, actor, expected_status
):
    provider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(actor, provider) as client:
        response = client.get("/api/v1/meetings/1/evaluations/summary")
    assert response.status_code == expected_status


def test_submit_trainee_evaluation_requires_checked_in_trainee(fake_uow):
    payload = {
        "target_user_id": TRAINER_ID,
        "is_anonymous": True,
        "scores": [
            {"criteria_code": EvaluationCriteriaCode.CONTENT_QUALITY.value, "score": 5}
        ],
        "feedback_text": "Rất dễ hiểu",
    }

    # Học viên đã check-in -> 201
    provider_ok = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(_principal(TRAINEE_CHECKED_IN_ID), provider_ok) as client:
        res_ok = client.post("/api/v1/meetings/1/evaluations/trainee", json=payload)
    assert res_ok.status_code == 201

    # Học viên chưa check-in -> 400
    provider_not_checked = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(_principal(TRAINEE_NOT_CHECKED_IN_ID), provider_not_checked) as client:
        res_not_checked = client.post(
            "/api/v1/meetings/1/evaluations/trainee", json=payload
        )
    assert res_not_checked.status_code == 400

    # Người ngoài không có trong buổi học -> 400/403
    provider_outsider = _StubMeetingProvider(_sample_meeting(), fake_uow)
    with _build_client(_principal(OUTSIDER_ID), provider_outsider) as client:
        res_outsider = client.post(
            "/api/v1/meetings/1/evaluations/trainee", json=payload
        )
    assert res_outsider.status_code in (400, 403)


# ---------------------------------------------------------------------------
# 4. Strict Anonymity End-to-End (HTTP JSON payload check)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "viewer",
    [
        _principal(SUPERUSER_ID, is_superuser=True),
        _principal(MANAGER_ID, permissions={MeetingPermission.MANAGE.value}),
        # Kể cả trường hợp chính người gửi có quyền superuser xem summary
        _principal(TRAINEE_CHECKED_IN_ID, is_superuser=True),
    ],
)
def test_anonymous_evaluation_never_leaks_identity_in_summary_http(fake_uow, viewer):
    anon_eval = MeetingEvaluation(
        id=11,
        meeting_id=1,
        reviewer_id=TRAINEE_CHECKED_IN_ID,
        target_user_id=TRAINER_ID,
        evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
        is_anonymous=True,
        average_score=5.0,
        scores=[
            EvaluationScoreItem(
                criteria_code=EvaluationCriteriaCode.CONTENT_QUALITY.value, score=5
            )
        ],
        feedback_text="Góp ý ẩn danh",
    )
    public_eval = MeetingEvaluation(
        id=12,
        meeting_id=1,
        reviewer_id=TRAINEE_NOT_CHECKED_IN_ID,
        target_user_id=TRAINER_ID,
        evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
        is_anonymous=False,
        average_score=4.0,
        scores=[
            EvaluationScoreItem(
                criteria_code=EvaluationCriteriaCode.CONTENT_QUALITY.value, score=4
            )
        ],
        feedback_text="Góp ý công khai",
    )

    provider = _StubMeetingProvider(
        _sample_meeting(), fake_uow, evaluations=[anon_eval, public_eval]
    )
    with _build_client(viewer, provider) as client:
        response = client.get("/api/v1/meetings/1/evaluations/summary")

    assert response.status_code == 200
    body = response.json()["data"]
    evals_by_id = {item["id"]: item for item in body["evaluations"]}

    # Phiếu ẩn danh: TUYỆT ĐỐI không lộ reviewer_id và reviewer
    assert evals_by_id[11]["is_anonymous"] is True
    assert evals_by_id[11]["reviewer_id"] is None
    assert evals_by_id[11]["reviewer"] is None

    # Phiếu công khai: vẫn hiển thị bình thường
    assert evals_by_id[12]["is_anonymous"] is False
    assert evals_by_id[12]["reviewer_id"] == TRAINEE_NOT_CHECKED_IN_ID
    assert evals_by_id[12]["reviewer"]["id"] == TRAINEE_NOT_CHECKED_IN_ID

    # Đảm bảo user_query KHÔNG bao giờ được gọi với ID của người đánh giá ẩn danh
    called_ids = set(provider.user_query.get_summaries_by_ids.await_args.args[0])
    assert TRAINEE_CHECKED_IN_ID not in called_ids


def test_my_submission_endpoint_isolated_per_trainee(fake_uow):
    anon_eval = MeetingEvaluation(
        id=11,
        meeting_id=1,
        reviewer_id=TRAINEE_CHECKED_IN_ID,
        target_user_id=TRAINER_ID,
        evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
        is_anonymous=True,
        average_score=5.0,
        scores=[
            EvaluationScoreItem(
                criteria_code=EvaluationCriteriaCode.CONTENT_QUALITY.value, score=5
            )
        ],
    )
    provider = _StubMeetingProvider(
        _sample_meeting(), fake_uow, evaluations=[anon_eval]
    )

    # Chính học viên đã nộp -> thấy phiếu của chính mình
    with _build_client(_principal(TRAINEE_CHECKED_IN_ID), provider) as client:
        res_owner = client.get("/api/v1/meetings/1/evaluations/my-submission")
    assert res_owner.status_code == 200
    assert res_owner.json()["data"]["id"] == 11
    assert res_owner.json()["data"]["is_anonymous"] is True

    # Học viên khác / Trainer / Admin gọi my-submission -> trả về null, không lộ phiếu của người khác
    for other in (
        _principal(TRAINEE_NOT_CHECKED_IN_ID),
        _principal(TRAINER_ID),
        _principal(SUPERUSER_ID, is_superuser=True),
    ):
        with _build_client(other, provider) as client:
            res_other = client.get("/api/v1/meetings/1/evaluations/my-submission")
        assert res_other.status_code == 200
        assert res_other.json()["data"] is None
