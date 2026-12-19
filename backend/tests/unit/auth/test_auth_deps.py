"""Unit tests for the async API-gateway auth dependencies in ``app.core.deps``."""

from collections.abc import Iterable

import pytest
from starlette.requests import Request

from app.core.config import settings
from app.core.deps import (
    PermissionChecker,
    _extract_raw_credentials,
    verify_manage_api_key,
)
from app.core.principal import AuthPrincipal, PrincipalType
from app.shared.domain.exceptions import (
    AuthenticationRequiredError,
    ForbiddenError,
)


def _request(
    headers: Iterable[tuple[bytes, bytes]] = (),
) -> Request:
    return Request(
        {
            "type": "http",
            "headers": list(headers),
            "query_string": b"",
            "cookies": {},
        }
    )


def test_permission_checker_success() -> None:
    principal = AuthPrincipal(
        actor_id=1,
        actor_type=PrincipalType.USER,
        name="User 1",
        permissions=frozenset({"homework:read"}),
    )

    checker = PermissionChecker("homework:read")
    assert checker(principal) == principal


def test_permission_checker_missing_permission() -> None:
    principal = AuthPrincipal(
        actor_id=1,
        actor_type=PrincipalType.USER,
        name="User 1",
        permissions=frozenset({"homework:read"}),
    )

    checker = PermissionChecker("homework:delete")
    with pytest.raises(ForbiddenError) as exc_info:
        checker(principal)

    assert "homework:delete" in exc_info.value.message
    assert exc_info.value.details == {"permission": "homework:delete"}


def test_permission_checker_superuser_bypass() -> None:
    superuser = AuthPrincipal(
        actor_id=99,
        actor_type=PrincipalType.USER,
        name="Superadmin",
        is_superuser=True,
    )

    checker = PermissionChecker("super.sensitive.permission")
    assert checker(superuser) == superuser


def test_permission_checker_accepts_enum_member() -> None:
    from app.core.permissions import HomeworkPermission

    principal = AuthPrincipal(
        actor_id=1,
        actor_type=PrincipalType.USER,
        name="User 1",
        permissions=frozenset({HomeworkPermission.READ.value}),
    )

    checker = PermissionChecker(HomeworkPermission.READ)
    assert checker(principal) == principal


def test_extract_raw_credentials_bearer_jwt() -> None:
    request = _request(headers=[(b"authorization", b"Bearer jwt-token")])
    assert _extract_raw_credentials(request) == ("jwt-token", None)


def test_extract_raw_credentials_bearer_api_key() -> None:
    request = _request(headers=[(b"authorization", b"Bearer sk-secret")])
    assert _extract_raw_credentials(request) == (None, "sk-secret")


def test_extract_raw_credentials_api_key_header() -> None:
    request = _request(headers=[(b"x-api-key", b"sk-header-key")])
    assert _extract_raw_credentials(request) == (None, "sk-header-key")


def test_extract_raw_credentials_cookie_token() -> None:
    request = _request(headers=[(b"cookie", b"access_token=cookie-jwt")])
    assert _extract_raw_credentials(request) == ("cookie-jwt", None)


def test_extract_raw_credentials_cookie_api_key() -> None:
    request = _request(headers=[(b"cookie", b"access_token=sk-cookie-key")])
    assert _extract_raw_credentials(request) == (None, "sk-cookie-key")


def test_extract_raw_credentials_missing() -> None:
    assert _extract_raw_credentials(_request()) == (None, None)


def test_verify_manage_api_key_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "MANAGE_API_KEY", "manage-secret")
    verify_manage_api_key(authorization="Bearer manage-secret")


def test_verify_manage_api_key_webhook_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "MANAGE_API_KEY", "manage-secret")
    verify_manage_api_key(x_webhook_secret="manage-secret")


def test_verify_manage_api_key_rejects_wrong_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "MANAGE_API_KEY", "manage-secret")
    with pytest.raises(AuthenticationRequiredError):
        verify_manage_api_key(authorization="Bearer wrong-key")


def test_verify_manage_api_key_rejects_missing_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "MANAGE_API_KEY", "")
    with pytest.raises(AuthenticationRequiredError):
        verify_manage_api_key(authorization="Bearer anything")
