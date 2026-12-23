"""
Pure Domain Error Hierarchy (Phase 1 — Framework-Free).

This module is part of the shared kernel and MUST stay free of any transport or
persistence dependency (no ``fastapi``, ``starlette`` or ``sqlalchemy`` imports).
Every business failure from the Domain and Application layers must raise one of
the subclasses below; the API layer maps them to HTTP responses through
:func:`get_http_status_for_domain_error`.
"""

from __future__ import annotations

from collections.abc import Mapping

DomainErrorDetails = dict[str, str | int | float | bool | None]

# HTTP status codes are declared as plain integers on purpose so this module never
# imports ``fastapi.status``/``starlette`` (architecture fitness rule).
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_CONFLICT = 409
HTTP_UNPROCESSABLE_ENTITY = 422


class DomainError(Exception):
    """Base class for every business/domain error.

    Attributes:
        error_code: Stable machine-readable identifier of the failure.
        message: Human readable message (safe to surface to API consumers).
        details: Structured metadata about the failure.
    """

    error_code: str = "DOMAIN_ERROR"
    default_message: str = "Đã xảy ra lỗi nghiệp vụ"

    def __init__(
        self,
        message: str | None = None,
        *,
        error_code: str | None = None,
        details: Mapping[str, str | int | float | bool | None] | None = None,
    ) -> None:
        resolved_message = message if message is not None else self.default_message
        self.message: str = resolved_message
        if error_code is not None:
            self.error_code = error_code
        self.details: DomainErrorDetails = dict(details or {})
        super().__init__(resolved_message)


class ValidationDomainError(DomainError):
    """Invalid input or Value Object/Aggregate invariant violation."""

    error_code = "VALIDATION_FAILED"
    default_message = "Dữ liệu không hợp lệ"


class BusinessRuleViolationError(DomainError):
    """Action rejected by a business rule."""

    error_code = "BUSINESS_RULE_VIOLATED"
    default_message = "Hành động không hợp lệ theo quy định nghiệp vụ"


class EntityNotFoundError(DomainError):
    """Requested entity does not exist."""

    error_code = "ENTITY_NOT_FOUND"
    default_message = "Không tìm thấy dữ liệu yêu cầu"


class ResourceConflictError(DomainError):
    """An equivalent/duplicated record already exists."""

    error_code = "RESOURCE_CONFLICT"
    default_message = "Dữ liệu đã tồn tại"


class CapacityExceededError(DomainError):
    """Capacity limit reached (e.g. meeting seats exhausted)."""

    error_code = "CAPACITY_EXCEEDED"
    default_message = "Đã vượt quá sức chứa cho phép"


class ConcurrencyConflictError(DomainError):
    """Optimistic concurrency version mismatch."""

    error_code = "CONCURRENCY_CONFLICT"
    default_message = "Dữ liệu đã bị thay đổi bởi giao dịch khác"


class AuthenticationRequiredError(DomainError):
    """Missing, expired or invalid credentials."""

    error_code = "AUTHENTICATION_REQUIRED"
    default_message = "Yêu cầu đăng nhập để thực hiện thao tác này"


class ForbiddenError(DomainError):
    """Authenticated actor lacks the required permission."""

    error_code = "FORBIDDEN"
    default_message = "Bạn không có quyền thực hiện thao tác này"


class InvalidStateTransitionError(DomainError):
    """Invalid transition on a state machine."""

    error_code = "INVALID_STATE_TRANSITION"
    default_message = "Chuyển trạng thái không hợp lệ"


_DOMAIN_ERROR_HTTP_STATUS: dict[type, int] = {
    InvalidStateTransitionError: HTTP_CONFLICT,
    ConcurrencyConflictError: HTTP_CONFLICT,
    CapacityExceededError: HTTP_CONFLICT,
    ResourceConflictError: HTTP_CONFLICT,
    AuthenticationRequiredError: HTTP_UNAUTHORIZED,
    ForbiddenError: HTTP_FORBIDDEN,
    EntityNotFoundError: HTTP_NOT_FOUND,
    BusinessRuleViolationError: HTTP_UNPROCESSABLE_ENTITY,
    ValidationDomainError: HTTP_BAD_REQUEST,
    DomainError: HTTP_BAD_REQUEST,
}


def get_http_status_for_domain_error(error: DomainError) -> int:
    """Map any :class:`DomainError` instance to its canonical HTTP status code."""

    for error_type in type(error).__mro__:
        status = _DOMAIN_ERROR_HTTP_STATUS.get(error_type)
        if status is not None:
            return status
    return HTTP_BAD_REQUEST


__all__ = [
    "AuthenticationRequiredError",
    "BusinessRuleViolationError",
    "CapacityExceededError",
    "ConcurrencyConflictError",
    "DomainError",
    "DomainErrorDetails",
    "EntityNotFoundError",
    "ForbiddenError",
    "InvalidStateTransitionError",
    "ResourceConflictError",
    "ValidationDomainError",
    "get_http_status_for_domain_error",
]
