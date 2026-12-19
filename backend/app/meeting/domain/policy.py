"""Centralized authorization policy for meeting management and evaluation."""

from __future__ import annotations

from app.core.permissions import MeetingPermission
from app.core.principal import AuthPrincipal
from app.meeting.domain.meeting import Meeting
from app.shared.domain.exceptions import ForbiddenError


class MeetingAuthorizationPolicy:
    """Permission-only policy for meeting ownership, management and evaluation."""

    @staticmethod
    def can_manage(
        actor: AuthPrincipal, meeting: Meeting | None = None
    ) -> bool:
        if actor.is_superuser or actor.has_permission(MeetingPermission.MANAGE):
            return True
        if meeting is not None and actor.id is not None:
            return meeting.created_by == actor.id or meeting.is_trainer(actor.id)
        return False

    @staticmethod
    def require_manage(
        actor: AuthPrincipal,
        meeting: Meeting | None = None,
        *,
        message: str = "Bạn không có quyền quản lý buổi học này",
    ) -> None:
        if not MeetingAuthorizationPolicy.can_manage(actor, meeting):
            raise ForbiddenError(
                message,
                details={"meeting_id": meeting.id if meeting is not None else None},
            )


__all__ = ["MeetingAuthorizationPolicy"]
