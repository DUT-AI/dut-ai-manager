"""PermissionRequest domain package."""

from app.permission_request.domain.approval_policy import (
    ApprovalPolicy,
    AutoApprovalPolicy,
    ManualApprovalPolicy,
    resolve_approval_policy,
)
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import (
    AbsencePayload,
    BasePermissionPayload,
    ChangeMeetingPayload,
    JoinMeetingPayload,
    LatePayload,
    OtherPayload,
    PermissionPayloadUnion,
    PostponePayload,
)
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)

__all__ = [
    "AbsencePayload",
    "ApprovalPolicy",
    "AutoApprovalPolicy",
    "BasePermissionPayload",
    "ChangeMeetingPayload",
    "JoinMeetingPayload",
    "LatePayload",
    "ManualApprovalPolicy",
    "OtherPayload",
    "PermissionCategory",
    "PermissionPayloadUnion",
    "PermissionRequest",
    "PermissionStatus",
    "PostponePayload",
    "resolve_approval_policy",
]
