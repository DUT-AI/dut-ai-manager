"""Unit tests for the Phase 1 domain error dictionary, redactor and principal."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.principal import AuthPrincipal, PrincipalType
from app.main import create_app
from app.shared.domain.exceptions import (
    AuthenticationRequiredError,
    BusinessRuleViolationError,
    CapacityExceededError,
    ConcurrencyConflictError,
    DomainError,
    EntityNotFoundError,
    ForbiddenError,
    InvalidStateTransitionError,
    ResourceConflictError,
    ValidationDomainError,
    get_http_status_for_domain_error,
)
from app.shared.domain.redaction import (
    REDACTED_PLACEHOLDER,
    redact_sensitive_data,
)

DOMAIN_ERROR_CASES = (
    (DomainError, "DOMAIN_ERROR", 400),
    (ValidationDomainError, "VALIDATION_FAILED", 400),
    (BusinessRuleViolationError, "BUSINESS_RULE_VIOLATED", 422),
    (EntityNotFoundError, "ENTITY_NOT_FOUND", 404),
    (ResourceConflictError, "RESOURCE_CONFLICT", 409),
    (CapacityExceededError, "CAPACITY_EXCEEDED", 409),
    (ConcurrencyConflictError, "CONCURRENCY_CONFLICT", 409),
    (AuthenticationRequiredError, "AUTHENTICATION_REQUIRED", 401),
    (ForbiddenError, "FORBIDDEN", 403),
    (InvalidStateTransitionError, "INVALID_STATE_TRANSITION", 409),
)


@pytest.mark.parametrize(("error_type", "error_code", "http_status"), DOMAIN_ERROR_CASES)
def test_domain_error_dictionary(error_type, error_code, http_status) -> None:
    error = error_type("Thông điệp kiểm thử", details={"entity": "Meeting"})

    assert isinstance(error, DomainError)
    assert error.error_code == error_code
    assert error.message == "Thông điệp kiểm thử"
    assert error.details == {"entity": "Meeting"}
    assert str(error) == "Thông điệp kiểm thử"
    assert get_http_status_for_domain_error(error) == http_status


def test_domain_error_uses_default_message_and_custom_error_code() -> None:
    default_error = ForbiddenError()
    assert default_error.message
    assert default_error.details == {}

    custom_error = DomainError("boom", error_code="CUSTOM_CODE")
    assert custom_error.error_code == "CUSTOM_CODE"


def _user_principal() -> AuthPrincipal:
    return AuthPrincipal(
        actor_id=10,
        actor_type=PrincipalType.USER,
        name="Member",
        email="member@example.com",
        role_names=["MEMBER"],
        permissions={"meeting.read"},
    )


def test_auth_principal_is_frozen_and_permission_aware() -> None:
    principal = _user_principal()

    assert principal.is_user is True
    assert principal.is_api_key is False
    assert principal.user_id == 10
    assert principal.id == 10
    assert principal.has_permission("meeting.read") is True
    assert principal.has_permission("meeting.delete") is False

    with pytest.raises(ValidationError):
        principal.name = "Other"  # type: ignore[misc]


def test_auth_principal_admin_bypass() -> None:
    admin = AuthPrincipal(
        actor_id=1,
        actor_type=PrincipalType.USER,
        name="Admin",
        role_names=["ADMIN"],
        is_superuser=True,
    )

    assert admin.has_permission("any.permission") is True


def test_api_key_principal_cannot_access_user_id() -> None:
    principal = AuthPrincipal(
        actor_id=5,
        actor_type=PrincipalType.API_KEY,
        name="Scanner",
        role_names=["SYSTEM"],
        permissions={"meeting.read"},
    )

    assert principal.is_api_key is True
    assert principal.id is None
    with pytest.raises(ForbiddenError) as exc_info:
        _ = principal.user_id

    assert exc_info.value.error_code == "FORBIDDEN"
    assert get_http_status_for_domain_error(exc_info.value) == 403


def test_redact_sensitive_data_flat_dict() -> None:
    payload = {
        "username": "alice",
        "password": "super-secret",
        "api_key": "sk-live-123",
    }

    redacted = redact_sensitive_data(payload)

    assert redacted["username"] == "alice"
    assert redacted["password"] == REDACTED_PLACEHOLDER
    assert redacted["api_key"] == REDACTED_PLACEHOLDER


def test_redact_sensitive_data_nested_structures_and_case_insensitivity() -> None:
    payload = {
        "user": {
            "name": "alice",
            "NEW_PASSWORD": "nested-secret",
        },
        "items": [
            {"Access_Token": "access-123", "note": "keep me"},
            {"Authorization": "Bearer abc"},
        ],
    }

    redacted = redact_sensitive_data(payload)

    assert redacted["user"]["name"] == "alice"
    assert redacted["user"]["NEW_PASSWORD"] == REDACTED_PLACEHOLDER
    assert redacted["items"][0]["Access_Token"] == REDACTED_PLACEHOLDER
    assert redacted["items"][0]["note"] == "keep me"
    assert redacted["items"][1]["Authorization"] == REDACTED_PLACEHOLDER


def test_redact_sensitive_data_json_string_body() -> None:
    body = json.dumps(
        {
            "email": "alice@example.com",
            "password": "super-secret",
            "profile": {"refresh_token": "refresh-123"},
        }
    )

    redacted = redact_sensitive_data(body)

    assert isinstance(redacted, str)
    assert "super-secret" not in redacted
    assert "refresh-123" not in redacted
    parsed = json.loads(redacted)
    assert parsed["email"] == "alice@example.com"
    assert parsed["password"] == REDACTED_PLACEHOLDER
    assert parsed["profile"]["refresh_token"] == REDACTED_PLACEHOLDER


def test_redact_sensitive_data_leaves_plain_strings_untouched() -> None:
    assert redact_sensitive_data("hello world") == "hello world"
    assert redact_sensitive_data(42) == 42
    assert redact_sensitive_data(None) is None


def test_global_domain_error_handler_returns_standard_envelope() -> None:
    app = create_app()

    @app.get("/__tests__/domain-error")
    async def _raise_domain_error() -> None:
        raise CapacityExceededError(
            "Buổi sinh hoạt đã hết chỗ ngồi (0/30)",
            details={"meeting_id": 42, "available_seats": 0},
        )

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/__tests__/domain-error")

    assert response.status_code == 409
    body = response.json()
    assert body["is_success"] is False
    assert body["error_code"] == "CAPACITY_EXCEEDED"
    assert body["message"] == "Buổi sinh hoạt đã hết chỗ ngồi (0/30)"
    assert body["details"] == {"meeting_id": 42, "available_seats": 0}
