"""
Pytest configuration and shared fixtures for unit, integration, and api test suites.

Phase 2 note: the legacy synchronous core (``app.core.context``/``database``,
``app.shared.infrastructure.database``/``base_repository``, ...) was deleted by
design, so any fixture that depends on it imports lazily. This keeps the Phase 2
gate suites collectable while the business modules are reconnected in Phases 3-6.
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


@pytest.fixture(scope="session")
def db_engine():
    """Engine kết nối tới cơ sở dữ liệu được cấu hình trong settings."""
    if settings.ENVIRONMENT == "production":
        raise RuntimeError(
            "Refusing to run database tests with ENVIRONMENT=production. "
            "Set ENVIRONMENT=local and point POSTGRES_DEV_DB to a test database."
        )
    if "prod" in (settings.POSTGRES_DEV_DB or "").lower():
        raise RuntimeError(
            f"Refusing to run database tests against '{settings.POSTGRES_DEV_DB}'. "
            "Use a dedicated dev/test database."
        )
    engine = create_engine(str(settings.SQLALCHEMY_DATABASE_URI))
    return engine


@pytest.fixture(scope="session")
def db_session_factory(db_engine):
    """Session factory cho DB."""
    return sessionmaker(bind=db_engine, autocommit=False, autoflush=False)


@pytest.fixture
def db_session(db_session_factory) -> Generator[Session, None, None]:
    """
    Session database cho từng test case.
    Tự động rollback khi kết thúc test để đảm bảo không làm bẩn dữ liệu.
    """
    session = db_session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def mock_current_user(db_engine):
    """Lấy một User active thật từ DB hoặc tạo user active có quyền Admin mặc định."""
    from app.user.domain.entity import UserEntity, UserStatus

    with db_engine.connect() as conn:
        user_row = conn.execute(
            text(
                "SELECT id, name, email FROM users "
                "WHERE is_deleted = false AND status = 'ACTIVE' "
                "ORDER BY id ASC LIMIT 1"
            )
        ).fetchone()

        if not user_row:
            result = conn.execute(
                text(
                    "INSERT INTO users (name, email, status, is_deleted) "
                    "VALUES ('Test Admin', 'test_admin_conftest@example.com', "
                    "'ACTIVE', false) "
                    "ON CONFLICT (email) DO UPDATE "
                    "SET status = 'ACTIVE', is_deleted = false "
                    "RETURNING id, name, email"
                )
            )
            conn.commit()
            user_row = result.fetchone()

    user_id = user_row[0]
    user_name = user_row[1]
    user_email = user_row[2]

    return UserEntity(
        id=user_id,
        name=user_name,
        email=user_email,
        timezone="Asia/Ho_Chi_Minh",
        status=UserStatus.ACTIVE,
    )


@pytest.fixture
def member_user(mock_current_user):
    """User thành viên bình thường, không có quyền đặc biệt trong catalog."""
    from app.user.domain.entity import UserEntity, UserStatus

    return UserEntity(
        id=mock_current_user.id,
        name=mock_current_user.name,
        email=mock_current_user.email,
        timezone="Asia/Ho_Chi_Minh",
        status=UserStatus.ACTIVE,
        permissions=set(),
    )


def _principal_for_user(
    user,
    *,
    is_superuser: bool,
    permissions: frozenset[str] = frozenset(),
):
    """Build the immutable ``AuthPrincipal`` matching a fixture user."""
    from app.core.principal import AuthPrincipal, PrincipalType

    return AuthPrincipal(
        actor_id=user.id,
        actor_type=PrincipalType.USER,
        name=user.name,
        is_superuser=is_superuser,
        permissions=permissions,
    )


@pytest.fixture
def api_client(mock_current_user) -> Generator:
    """TestClient gọi API FastAPI với principal superuser."""
    from starlette.testclient import TestClient

    from app.core.deps import get_current_principal
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_current_principal] = lambda: _principal_for_user(
        mock_current_user, is_superuser=True
    )
    client = TestClient(app, raise_server_exceptions=False)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_client(api_client):
    """Alias cho api_client có superuser principal."""
    return api_client


@pytest.fixture
def member_client(member_user) -> Generator:
    """TestClient gọi API với principal chỉ có quyền mặc định (để kiểm thử 403)."""
    from starlette.testclient import TestClient

    from app.core.deps import get_current_principal
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_current_principal] = lambda: _principal_for_user(
        member_user, is_superuser=False
    )
    client = TestClient(app, raise_server_exceptions=False)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def unauth_client() -> Generator:
    """TestClient không đăng nhập (để kiểm thử 401 Unauthorized)."""
    from starlette.testclient import TestClient

    from app.main import create_app

    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client
