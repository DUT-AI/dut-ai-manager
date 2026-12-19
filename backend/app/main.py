"""FastAPI Gateway v2 (Phase 2 async core).

The HTTP process is now a thin gateway: it only wires the transport-agnostic
``InfrastructureProvider`` and HTTP concerns (CORS, static assets, exception
envelopes). APScheduler, request-container ContextVars, ``set_user_context`` and
business module providers/routers are gone; they are re-attached progressively
in Phases 3-6 once each module is migrated to the async core.
"""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast

from dishka import AsyncContainer, make_async_container
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth.controller import router as auth_router
from app.auth.providers import AuthProvider
from app.billing.controller import router as billing_router
from app.billing.providers import BillingProvider
from app.bonus_point.controller import router as bonus_point_router
from app.bonus_point.providers import BonusPointProvider
from app.chatbot.controller import router as chatbot_router
from app.chatbot.providers import ChatbotProvider
from app.core.logging_config import setup_logging
from app.duty.controller import router as duty_router
from app.duty.providers import DutyProvider
from app.expense.controller import router as expense_router
from app.expense.providers import ExpenseProvider
from app.homework.controller import router as homework_router
from app.homework.providers import HomeworkProvider
from app.meeting.controller import router as meeting_router
from app.meeting.providers import MeetingProvider
from app.permission_request.controller import router as permission_request_router
from app.permission_request.providers import PermissionRequestProvider
from app.rbac.controller import router as rbac_router
from app.rbac.providers import RbacProvider
from app.reminder.controller import router as reminder_router
from app.reminder.providers import ReminderProvider
from app.report.controller import router as report_router
from app.report.providers import ReportProvider
from app.shared.application.response import BadRequestException
from app.shared.domain.exceptions import (
    DomainError,
    get_http_status_for_domain_error,
)
from app.shared.domain.redaction import redact_sensitive_data
from app.shared.providers import InfrastructureProvider
from app.team.controller import router as team_router
from app.team.providers import TeamProvider
from app.user.controller import router as user_router
from app.user.providers import UserProvider
from app.violation.controller import router as violation_router
from app.violation.providers import ViolationProvider
from app.zalo.controller import router as zalo_router
from app.zalo.providers import ZaloProvider


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start/stop the gateway with no scheduler or request ContextVars."""
    logger.info("🚀 Starting FastAPI Gateway v2...")
    logger.info("🚀 Gateway started")
    yield
    logger.info("🛑 Gateway shutting down...")
    await app.state.dishka_container.close()
    logger.info("👋 Gateway shutdown complete")


async def _read_request_body(request: Request) -> str | None:
    try:
        body_bytes = await request.body()
    except Exception:
        return "<Could not read body>"
    if not body_bytes:
        return None
    return body_bytes.decode()


async def _validation_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    validation_error = cast(RequestValidationError, exc)
    errors = validation_error.errors()
    logger.error(f"Validation error for {request.method} {request.url.path}")
    logger.error(f"Error details: {redact_sensitive_data(errors)}")

    body = validation_error.body
    if body is None:
        body = await _read_request_body(request)
    elif isinstance(body, bytes | bytearray):
        body = bytes(body).decode(errors="replace")

    logger.error(f"Request body: {redact_sensitive_data(body)}")

    return JSONResponse(
        status_code=422,
        content={
            "is_success": False,
            "status_code": 422,
            "message": "Dữ liệu không hợp lệ",
            "data": errors,
        },
    )


async def _bad_request_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    bad_request = cast(BadRequestException, exc)
    body = await _read_request_body(request)
    if body is None:
        body = "None"

    logger.warning(
        f"Validation error for {request.method} {request.url.path} "
        f"with body {redact_sensitive_data(body)}"
    )
    logger.warning(f"Error details: {bad_request.message}")

    return JSONResponse(
        status_code=bad_request.status_code,
        content={
            "is_success": False,
            "status_code": bad_request.status_code,
            "message": bad_request.message,
            "data": bad_request.data,
        },
    )


async def _domain_error_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    domain_error = cast(DomainError, exc)
    body = await _read_request_body(request)
    if body is None:
        body = "None"

    logger.warning(
        f"Domain error {domain_error.error_code} for "
        f"{request.method} {request.url.path} "
        f"with body {redact_sensitive_data(body)}"
    )
    logger.warning(
        f"Error details: {domain_error.message} | {domain_error.details}"
    )

    return JSONResponse(
        status_code=get_http_status_for_domain_error(domain_error),
        content={
            "is_success": False,
            "error_code": domain_error.error_code,
            "message": domain_error.message,
            "data": None,
            "details": domain_error.details,
        },
    )


async def _http_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    http_error = cast(StarletteHTTPException, exc)
    logger.error(
        f"HTTP {http_error.status_code} error for "
        f"{request.method} {request.url.path}"
    )
    logger.error(f"Error details: {http_error.detail}")

    return JSONResponse(
        status_code=http_error.status_code,
        content={
            "is_success": False,
            "status_code": http_error.status_code,
            "message": str(http_error.detail),
            "data": None,
        },
    )


async def _exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(f"Unhandled exception for {request.method} {request.url.path}")
    logger.exception(f"Error details: {exc}")

    return JSONResponse(
        status_code=500,
        content={
            "is_success": False,
            "status_code": 500,
            "message": "Đã xảy ra lỗi, liên hệ với admin",
            "data": None,
        },
    )


def _build_container() -> AsyncContainer:
    return make_async_container(
        InfrastructureProvider(),
        UserProvider(),
        RbacProvider(),
        TeamProvider(),
        AuthProvider(),
        MeetingProvider(),
        HomeworkProvider(),
        DutyProvider(),
        PermissionRequestProvider(),
        ViolationProvider(),
        BonusPointProvider(),
        ZaloProvider(),
        BillingProvider(),
        ExpenseProvider(),
        ReminderProvider(),
        ReportProvider(),
        ChatbotProvider(),
    )


def _register_routers(app: FastAPI) -> None:
    app.include_router(user_router, prefix="/api/v1")
    app.include_router(rbac_router, prefix="/api/v1")
    app.include_router(team_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(meeting_router, prefix="/api/v1")
    app.include_router(homework_router, prefix="/api/v1")
    app.include_router(duty_router, prefix="/api/v1")
    app.include_router(permission_request_router, prefix="/api/v1")
    app.include_router(violation_router, prefix="/api/v1")
    app.include_router(bonus_point_router, prefix="/api/v1")
    app.include_router(zalo_router, prefix="/api/v1")
    app.include_router(billing_router, prefix="/api/v1")
    app.include_router(expense_router, prefix="/api/v1")
    app.include_router(reminder_router, prefix="/api/v1")
    app.include_router(report_router, prefix="/api/v1")
    app.include_router(chatbot_router, prefix="/api/v1")


def _configure_middleware(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://localhost:8001",
            "https://test.phuocnguyn.id.vn",
            "zalo://miniapp",
            "https://h5.zdn.vn",
        ],
        allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def _mount_static_assets(app: FastAPI) -> None:
    assets_dir = Path(__file__).resolve().parent / "assets"
    if assets_dir.is_dir():
        app.mount(
            "/static/assets",
            StaticFiles(directory=str(assets_dir)),
            name="static_assets",
        )


def _register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        RequestValidationError, _validation_exception_handler
    )
    app.add_exception_handler(BadRequestException, _bad_request_exception_handler)
    app.add_exception_handler(DomainError, _domain_error_exception_handler)
    app.add_exception_handler(
        StarletteHTTPException, _http_exception_handler
    )
    app.add_exception_handler(Exception, _exception_handler)


def create_app() -> FastAPI:
    setup_logging()

    app = FastAPI(
        title="DUT AI Manager API",
        description="API for DUT AI Manager",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
        openapi_url="/api/v1/openapi.json",
    )

    container = _build_container()
    setup_dishka(container, app)
    _register_routers(app)
    _configure_middleware(app)
    _mount_static_assets(app)
    _register_exception_handlers(app)

    @app.get("/health")
    async def health_check():
        return {"status": "healthy"}

    return app


app = create_app()
