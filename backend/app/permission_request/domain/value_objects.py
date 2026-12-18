"""Pure value objects for the ``permission_request`` domain."""

from enum import StrEnum


class PermissionCategory(StrEnum):
    """Phân loại đơn xin phép."""

    ABSENCE = "ABSENCE"
    LATE = "LATE"
    POSTPONE = "POSTPONE"
    CHANGE_MEETING = "CHANGE_MEETING"
    JOIN_MEETING = "JOIN_MEETING"
    OTHER = "OTHER"


class PermissionStatus(StrEnum):
    """Trạng thái của đơn xin phép trong State Machine."""

    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


__all__ = ["PermissionCategory", "PermissionStatus"]
