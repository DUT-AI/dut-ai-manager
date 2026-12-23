"""Comprehensive authorization tests for the ``permission_request`` domain.

Covers:
- HTTP route-level RBAC guards (401 unauthenticated, 403 missing permission,
  200/201 authorized) across all endpoints in ``permission_request/controller.py``.
- Strict separation between ``permission_request:create``,
  ``permission_request:update`` (editing content only — CANNOT approve/reject/cancel
  others), and ``permission_request:manage`` (approve, reject, cancel others).
- Handler-level ownership & state checks in ``CancelPermissionRequestCommandHandler``,
  ``ApprovePermissionRequestCommandHandler``, and
  ``RejectPermissionRequestCommandHandler``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.testclient import TestClient

from app.core.deps import get_current_principal
from app.core.permissions import PermissionRequestPermission
from app.core.principal import AuthPrincipal, PrincipalType
from app.permission_request.application.commands import (
    ApprovePermissionRequestCommandHandler,
    CancelPermissionRequestCommandHandler,
    RejectPermissionRequestCommandHandler,
    SubmitPermissionRequestCommandHandler,
)
from app.permission_request.application.queries import (
    GetPermissionRequestDetailQueryHandler,
    ListPermissionRequestsQueryHandler,
)
from app.permission_request.contracts import PermissionRequestSummaryDto
from app.permission_request.controller import router as permission_request_router
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import OtherPayload
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.permission_request.schemas import (
    PermissionRequestApproveRequest,
    PermissionRequestCancelRequest,
    PermissionRequestDetailDto,
    PermissionRequestRejectRequest,
)
from app.shared.domain.exceptions import (
    AuthenticationRequiredError,
    DomainError,
    ForbiddenError,
    get_http_status_for_domain_error,
)

# ---------------------------------------------------------------------------
# Principal & DTO helpers
# ---------------------------------------------------------------------------


def _principal(
    actor_id: int = 100,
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
        role_names=["superuser" if is_superuser else "member"],
        permissions=frozenset(permissions),
    )


def _sample_detail(request_id: int = 1, user_id: int = 100) -> PermissionRequestDetailDto:
    now = datetime.now(UTC)
    return PermissionRequestDetailDto(
        id=request_id,
        user_id=user_id,
        category=PermissionCategory.OTHER,
        status=PermissionStatus.SUBMITTED,
        payload=OtherPayload(),
        meeting_id=None,
        old_meeting_id=None,
        homework_id=None,
        start_time=None,
        note="Xin phép kiểm thử",
        decided_by=None,
        decided_at=None,
        decision_note=None,
        cancelled_by=None,
        cancelled_at=None,
        cancel_reason=None,
        created_at=now,
        updated_at=now,
    )


class _FakeUoW:
    """Minimal AsyncUnitOfWork fake for handler unit tests."""

    def __init__(self) -> None:
        self.commits = 0
        self.tracked: list[tuple[object, str | None]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    def track(self, aggregate: object, aggregate_type: str | None = None) -> None:
        self.tracked.append((aggregate, aggregate_type))

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        return None


@pytest.fixture
def fake_uow() -> _FakeUoW:
    return _FakeUoW()


def _sample_summary(request_id: int = 1, user_id: int = 100) -> PermissionRequestSummaryDto:
    now = datetime.now(UTC)
    return PermissionRequestSummaryDto(
        id=request_id,
        user_id=user_id,
        category=PermissionCategory.OTHER,
        status=PermissionStatus.SUBMITTED,
        note="Xin phép kiểm thử",
        meeting_id=None,
        old_meeting_id=None,
        homework_id=None,
        start_time=None,
        created_at=now,
    )


class _StubPermissionRequestProvider(Provider):
    """Provides mocked CQRS handlers for fast, DB-free HTTP RBAC tests."""

    def __init__(self) -> None:
        super().__init__()
        self.list_handler = AsyncMock(spec=ListPermissionRequestsQueryHandler)
        self.list_handler.execute.return_value = ([_sample_summary()], 1)

        self.detail_handler = AsyncMock(spec=GetPermissionRequestDetailQueryHandler)
        self.detail_handler.execute.return_value = _sample_detail()

        self.submit_handler = AsyncMock(spec=SubmitPermissionRequestCommandHandler)
        self.submit_handler.execute.return_value = _sample_detail()

        self.approve_handler = AsyncMock(spec=ApprovePermissionRequestCommandHandler)
        self.approve_handler.execute.return_value = _sample_detail()

        self.reject_handler = AsyncMock(spec=RejectPermissionRequestCommandHandler)
        self.reject_handler.execute.return_value = _sample_detail()

        self.cancel_handler = AsyncMock(spec=CancelPermissionRequestCommandHandler)
        self.cancel_handler.execute.return_value = _sample_detail()

    @provide(scope=Scope.REQUEST)
    def provide_list(self) -> ListPermissionRequestsQueryHandler:
        return self.list_handler

    @provide(scope=Scope.REQUEST)
    def provide_detail(self) -> GetPermissionRequestDetailQueryHandler:
        return self.detail_handler

    @provide(scope=Scope.REQUEST)
    def provide_submit(self) -> SubmitPermissionRequestCommandHandler:
        return self.submit_handler

    @provide(scope=Scope.REQUEST)
    def provide_approve(self) -> ApprovePermissionRequestCommandHandler:
        return self.approve_handler

    @provide(scope=Scope.REQUEST)
    def provide_reject(self) -> RejectPermissionRequestCommandHandler:
        return self.reject_handler

    @provide(scope=Scope.REQUEST)
    def provide_cancel(self) -> CancelPermissionRequestCommandHandler:
        return self.cancel_handler


def _build_client(
    principal: AuthPrincipal | None,
    provider: _StubPermissionRequestProvider | None = None,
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

    stub_provider = provider or _StubPermissionRequestProvider()
    container = make_async_container(stub_provider)
    setup_dishka(container, app)
    app.include_router(permission_request_router, prefix="/api/v1")

    if principal is None:
        async def _unauth():
            raise AuthenticationRequiredError("Not authenticated")

        app.dependency_overrides[get_current_principal] = _unauth
    else:
        app.dependency_overrides[get_current_principal] = lambda: principal

    return TestClient(app, raise_server_exceptions=False)


# ---------------------------------------------------------------------------
# 1. HTTP Route-level RBAC Matrix
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/api/v1/permissions", None),
        ("GET", "/api/v1/permissions/1", None),
        ("POST", "/api/v1/permissions", {"category": "OTHER", "note": "Test"}),
        ("POST", "/api/v1/permissions/1/approve", {"decision_note": "OK"}),
        ("POST", "/api/v1/permissions/1/reject", {"decision_note": "No"}),
        ("POST", "/api/v1/permissions/1/cancel", {"cancel_reason": "Hủy"}),
    ],
)
def test_permission_request_endpoints_require_authentication(method, path, payload):
    with _build_client(principal=None) as client:
        response = client.request(method, path, json=payload)
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("permissions", "is_superuser", "expected_status"),
    [
        (set(), False, 403),
        ({PermissionRequestPermission.READ.value}, False, 403),
        ({PermissionRequestPermission.UPDATE.value}, False, 403),
        ({PermissionRequestPermission.MANAGE.value}, False, 403),
        ({PermissionRequestPermission.CREATE.value}, False, 201),
        (set(), True, 201),
    ],
)
def test_create_permission_request_requires_create_permission(
    permissions, is_superuser, expected_status
):
    actor = _principal(10, is_superuser=is_superuser, permissions=permissions)
    provider = _StubPermissionRequestProvider()
    with _build_client(actor, provider) as client:
        response = client.post(
            "/api/v1/permissions",
            json={"category": "OTHER", "note": "Xin phép việc riêng"},
        )
    assert response.status_code == expected_status
    if expected_status == 201:
        provider.submit_handler.execute.assert_awaited_once()
    else:
        provider.submit_handler.execute.assert_not_awaited()


@pytest.mark.parametrize(
    ("endpoint", "payload"),
    [
        ("/api/v1/permissions/1/approve", {"decision_note": "Đồng ý"}),
        ("/api/v1/permissions/1/reject", {"decision_note": "Không hợp lệ"}),
    ],
)
@pytest.mark.parametrize(
    ("permissions", "is_superuser", "expected_status"),
    [
        # Không có quyền -> 403
        (set(), False, 403),
        # Chỉ có READ / CREATE / DELETE -> 403
        ({PermissionRequestPermission.READ.value}, False, 403),
        ({PermissionRequestPermission.CREATE.value}, False, 403),
        ({PermissionRequestPermission.READ_ALL.value}, False, 403),
        # Chỉ có UPDATE (quyền sửa nội dung đơn) -> PHẢI bị chặn 403 khi duyệt/từ chối
        ({PermissionRequestPermission.UPDATE.value}, False, 403),
        # Có MANAGE (không cần UPDATE) -> 200
        ({PermissionRequestPermission.MANAGE.value}, False, 200),
        # Superuser -> 200
        (set(), True, 200),
    ],
)
def test_approve_and_reject_require_manage_not_update(
    endpoint, payload, permissions, is_superuser, expected_status
):
    actor = _principal(20, is_superuser=is_superuser, permissions=permissions)
    provider = _StubPermissionRequestProvider()
    with _build_client(actor, provider) as client:
        response = client.post(endpoint, json=payload)
    assert response.status_code == expected_status


@pytest.mark.parametrize("path", ["/api/v1/permissions", "/api/v1/permissions/1"])
@pytest.mark.parametrize(
    ("permissions", "is_superuser", "expected_status"),
    [
        (set(), False, 403),
        ({PermissionRequestPermission.CREATE.value}, False, 403),
        ({PermissionRequestPermission.UPDATE.value}, False, 403),
        ({PermissionRequestPermission.READ.value}, False, 200),
        (set(), True, 200),
    ],
)
def test_read_permission_requests_requires_read_permission(
    path, permissions, is_superuser, expected_status
):
    actor = _principal(30, is_superuser=is_superuser, permissions=permissions)
    with _build_client(actor) as client:
        response = client.get(path)
    assert response.status_code == expected_status


# ---------------------------------------------------------------------------
# 2. Handler-level Ownership & Manage Rules for Cancel / Approve / Reject
# ---------------------------------------------------------------------------


def _submitted_request(request_id: int = 50, created_by: int = 100) -> PermissionRequest:
    req = PermissionRequest.submit(
        created_by=created_by,
        category=PermissionCategory.OTHER,
        payload=OtherPayload(),
        note="Đơn kiểm thử",
        now=datetime.now(UTC),
    )
    req.id = request_id
    return req


def _approved_request(request_id: int = 51, created_by: int = 100) -> PermissionRequest:
    req = _submitted_request(request_id=request_id, created_by=created_by)
    req.approve(decided_by=1, decision_note="OK", now=datetime.now(UTC))
    return req


@pytest.mark.asyncio
async def test_cancel_own_submitted_request_allowed_without_manage(fake_uow):
    req = _submitted_request(created_by=100)
    repo = AsyncMock()
    repo.get_by_id_for_update.return_value = req
    strategy_registry = MagicMock()

    handler = CancelPermissionRequestCommandHandler(repo, fake_uow, strategy_registry)
    # Chủ đơn (user 100) không có quyền MANAGE vẫn tự hủy được đơn của mình
    result = await handler.execute(
        request_id=50,
        data=PermissionRequestCancelRequest(cancel_reason="Không cần nữa"),
        actor=_principal(100, permissions=set()),
    )

    assert result.status == PermissionStatus.CANCELLED
    repo.update.assert_awaited_once()
    strategy_registry.get.assert_not_called()
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_cancel_own_approved_request_reverts_facade(fake_uow):
    req = _approved_request(created_by=100)
    repo = AsyncMock()
    repo.get_by_id_for_update.return_value = req
    strategy = AsyncMock()
    strategy_registry = MagicMock()
    strategy_registry.get.return_value = strategy

    handler = CancelPermissionRequestCommandHandler(repo, fake_uow, strategy_registry)
    result = await handler.execute(
        request_id=51,
        data=PermissionRequestCancelRequest(cancel_reason="Đi họp lại được"),
        actor=_principal(100, permissions=set()),
    )

    assert result.status == PermissionStatus.CANCELLED
    strategy.on_deleted.assert_awaited_once()
    assert fake_uow.commits == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "permissions",
    [
        set(),
        {PermissionRequestPermission.READ.value},
        {PermissionRequestPermission.CREATE.value},
        {PermissionRequestPermission.READ_ALL.value},
        # Quyền UPDATE chỉ để sửa thông tin đơn — KHÔNG được hủy đơn của người khác
        {PermissionRequestPermission.UPDATE.value},
    ],
)
async def test_cancel_other_users_request_blocked_without_manage(
    fake_uow, permissions
):
    req = _submitted_request(created_by=100)
    repo = AsyncMock()
    repo.get_by_id_for_update.return_value = req
    strategy_registry = MagicMock()

    handler = CancelPermissionRequestCommandHandler(repo, fake_uow, strategy_registry)
    with pytest.raises(
        ForbiddenError, match="Bạn không có quyền hủy đơn xin phép này"
    ) as exc_info:
        await handler.execute(
            request_id=50,
            data=PermissionRequestCancelRequest(cancel_reason="Hủy hộ"),
            actor=_principal(200, permissions=permissions),
        )

    assert get_http_status_for_domain_error(exc_info.value) == 403
    repo.update.assert_not_awaited()
    assert fake_uow.commits == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("permissions", "is_superuser"),
    [
        ({PermissionRequestPermission.MANAGE.value}, False),
        (set(), True),
    ],
)
async def test_cancel_other_users_request_allowed_with_manage_or_superuser(
    fake_uow, permissions, is_superuser
):
    req = _approved_request(created_by=100)
    repo = AsyncMock()
    repo.get_by_id_for_update.return_value = req
    strategy = AsyncMock()
    strategy_registry = MagicMock()
    strategy_registry.get.return_value = strategy

    handler = CancelPermissionRequestCommandHandler(repo, fake_uow, strategy_registry)
    result = await handler.execute(
        request_id=51,
        data=PermissionRequestCancelRequest(cancel_reason="Admin hủy đơn"),
        actor=_principal(200, is_superuser=is_superuser, permissions=permissions),
    )

    assert result.status == PermissionStatus.CANCELLED
    strategy.on_deleted.assert_awaited_once()
    assert fake_uow.commits == 1


@pytest.mark.asyncio
async def test_approve_reject_cancel_block_missing_actor_id(fake_uow):
    anonymous_actor = AuthPrincipal(
        actor_id=None,
        actor_type=PrincipalType.USER,
        name="No ID",
        is_superuser=True,
    )
    repo = AsyncMock()
    strategy_registry = MagicMock()

    with pytest.raises(ForbiddenError):
        await ApprovePermissionRequestCommandHandler(repo, fake_uow).execute(
            1, PermissionRequestApproveRequest(), anonymous_actor
        )
    with pytest.raises(ForbiddenError):
        await RejectPermissionRequestCommandHandler(repo, fake_uow).execute(
            1, PermissionRequestRejectRequest(decision_note="No"), anonymous_actor
        )
    with pytest.raises(ForbiddenError):
        await CancelPermissionRequestCommandHandler(
            repo, fake_uow, strategy_registry
        ).execute(
            1, PermissionRequestCancelRequest(cancel_reason="No"), anonymous_actor
        )
    assert fake_uow.commits == 0
