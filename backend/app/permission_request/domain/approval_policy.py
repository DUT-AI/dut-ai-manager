"""Approval policies for ``permission_request`` categories."""

from __future__ import annotations

from typing import Protocol

from app.permission_request.domain.value_objects import PermissionCategory


class ApprovalPolicy(Protocol):
    """Policy deciding whether a request category requires manual approval."""

    def requires_manual_approval(self, category: PermissionCategory) -> bool: ...


class AutoApprovalPolicy(ApprovalPolicy):
    """Auto-approval policy used for ABSENCE/LATE/POSTPONE/CHANGE_MEETING/JOIN_MEETING."""

    def requires_manual_approval(self, category: PermissionCategory) -> bool:
        return False


class ManualApprovalPolicy(ApprovalPolicy):
    """Manual approval policy used for OTHER requests."""

    def requires_manual_approval(self, category: PermissionCategory) -> bool:
        return True


def resolve_approval_policy(category: PermissionCategory) -> ApprovalPolicy:
    """Return the canonical policy for one category."""
    if category == PermissionCategory.OTHER:
        return ManualApprovalPolicy()
    return AutoApprovalPolicy()


__all__ = [
    "ApprovalPolicy",
    "AutoApprovalPolicy",
    "ManualApprovalPolicy",
    "resolve_approval_policy",
]
