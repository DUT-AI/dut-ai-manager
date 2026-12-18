"""FastAPI Gateway v2 (Phase 2 async core).

The HTTP process is now a thin gateway: it only wires the transport-agnostic
``InfrastructureProvider`` and HTTP concerns (CORS, static assets, exception
envelopes). APScheduler, request-container ContextVars, ``set_user_context`` and
business module providers/routers are gone; they are re-attached progressively
in Phases 3-6 once each module is migrated to the async core.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from dishka import make_async_container
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth.controller import router as auth_router
from app.auth.providers import AuthProvider
from app.core.logging_config import setup_logging
from app.duty.controller import router as duty_router
from app.duty.providers import DutyProvider
from app.homework.controller import router as homework_router
from app.homework.providers import HomeworkProvider
from app.meeting.controller import router as meeting_router
from app.meeting.providers import MeetingProvider
from app.rbac.controller import router as rbac_router
from app.rbac.providers import RbacProvider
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start/stop the gateway with no scheduler or request ContextVars."""
    logger.info("🚀 Starting FastAPI Gateway v2...")
    logger.info("🚀 Gateway started")
    yield
    logger.info("🛑 Gateway shutting down...")
    await app.state.dishka_container.close()
    logger.info("👋 Gateway shutdown complete")


def create_app() -> FastAPI:  # noqa: C901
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

    container = make_async_container(
        InfrastructureProvider(),
        UserProvider(),
        RbacProvider(),
        TeamProvider(),
        AuthProvider(),
        MeetingProvider(),
        HomeworkProvider(),
        DutyProvider(),
    )
    setup_dishka(container, app)

    app.include_router(user_router, prefix="/api/v1")
    app.include_router(rbac_router, prefix="/api/v1")
    app.include_router(team_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(meeting_router, prefix="/api/v1")
    app.include_router(homework_router, prefix="/api/v1")
    app.include_router(duty_router, prefix="/api/v1")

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

    assets_dir = Path(__file__).resolve().parent / "assets"
    if assets_dir.is_dir():
        app.mount(
            "/static/assets",
            StaticFiles(directory=str(assets_dir)),
            name="static_assets",
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request, exc):
        logger.error(f"Validation error for {request.method} {request.url.path}")
        logger.error(f"Error details: {redact_sensitive_data(exc.errors())}")

        body = exc.body
        if body is None:
            try:
                body_bytes = await request.body()
                body = body_bytes.decode() if body_bytes else None
            except Exception:
                body = "<Could not read body>"
        elif isinstance(body, bytes | bytearray):
            body = bytes(body).decode(errors="replace")

        logger.error(f"Request body: {redact_sensitive_data(body)}")

        return JSONResponse(
            status_code=422,
            content={
                "is_success": False,
                "status_code": 422,
                "message": "Dữ liệu không hợp lệ",
                "data": exc.errors(),
            },
        )

    @app.exception_handler(BadRequestException)
    async def bad_request_exception_handler(request, exc: BadRequestException):
        try:
            body_bytes = await request.body()
            body = body_bytes.decode() if body_bytes else "None"
        except Exception:
            body = "<Could not read body>"

        logger.warning(
            f"Validation error for {request.method} {request.url.path} "
            f"with body {redact_sensitive_data(body)}"
        )
        logger.warning(f"Error details: {exc.message}")

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "is_success": False,
                "status_code": exc.status_code,
                "message": exc.message,
                "data": exc.data,
            },
        )

    @app.exception_handler(DomainError)
    async def domain_error_exception_handler(request, exc: DomainError):
        try:
            body_bytes = await request.body()
            body = body_bytes.decode() if body_bytes else "None"
        except Exception:
            body = "<Could not read body>"

        logger.warning(
            f"Domain error {exc.error_code} for {request.method} {request.url.path} "
            f"with body {redact_sensitive_data(body)}"
        )
        logger.warning(f"Error details: {exc.message} | {exc.details}")

        return JSONResponse(
            status_code=get_http_status_for_domain_error(exc),
            content={
                "is_success": False,
                "error_code": exc.error_code,
                "message": exc.message,
                "data": None,
                "details": exc.details,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request, exc):
        logger.error(
            f"HTTP {exc.status_code} error for {request.method} {request.url.path}"
        )
        logger.error(f"Error details: {exc.detail}")

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "is_success": False,
                "status_code": exc.status_code,
                "message": str(exc.detail),
                "data": None,
            },
        )

    @app.exception_handler(Exception)
    async def exception_handler(request, exc):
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

    @app.get("/health")
    async def health_check():
        return {"status": "healthy"}

    return app


app = create_app()
