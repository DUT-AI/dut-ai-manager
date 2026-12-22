"""Centralized authorization policy for meeting management and evaluation."""

from __future__ import annotations

from app.core.permissions import MeetingPermission
from app.core.principal import AuthPrincipal
from app.meeting.domain.meeting import Meeting
from app.shared.domain.exceptions import ForbiddenError


class MeetingAuthorizationPolicy:
    """Permission-only policy for meeting ownership, management and evaluation."""

    @staticmethod
    def can_manage(actor: AuthPrincipal, meeting: Meeting | None = None) -> bool:
        """Admin/meeting:manage or the meeting creator can manage meeting & attendance.

        Assigned trainers are NOT granted management or manual check-in rights.
        """
        if actor.is_superuser or actor.has_permission(MeetingPermission.MANAGE):
            return True
        if meeting is not None and actor.id is not None:
            return meeting.created_by == actor.id
        return False

    @staticmethod
    def can_view_evaluation_summary(actor: AuthPrincipal) -> bool:
        """Only Admin or users with meeting:manage may view evaluation summaries."""
        return actor.is_superuser or actor.has_permission(MeetingPermission.MANAGE)

    @staticmethod
    def can_submit_overall_evaluation(
        actor: AuthPrincipal, meeting: Meeting
    ) -> bool:
        """Only assigned Trainers of this specific meeting may submit overall evaluation."""
        return actor.id is not None and meeting.is_trainer(actor.id)

    @staticmethod
    def can_view_overall_evaluation(
        actor: AuthPrincipal, meeting: Meeting
    ) -> bool:
        """Admin/meeting:manage or assigned Trainers of this meeting may view overall evaluation."""
        return MeetingAuthorizationPolicy.can_view_evaluation_summary(
            actor
        ) or MeetingAuthorizationPolicy.can_submit_overall_evaluation(actor, meeting)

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
