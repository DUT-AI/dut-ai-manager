"""Ownership/permission dependencies for meeting endpoints."""

from __future__ import annotations

from dishka.integrations.fastapi import FromDishka, inject

from app.core.deps import CurrentUser
from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.domain.policy import MeetingAuthorizationPolicy
from app.shared.domain.exceptions import EntityNotFoundError, ForbiddenError


@inject
async def check_meeting_ownership(
    meeting_id: int,
    current_user: CurrentUser,
    meeting_repo: FromDishka[MeetingRepositoryPort],
) -> None:
    """Allow manager permission or the meeting creator (NOT assigned trainers)."""
    if MeetingAuthorizationPolicy.can_manage(current_user):
        return

    meeting = await meeting_repo.get_by_id(meeting_id)
    if meeting is None:
        raise EntityNotFoundError(
            "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
        )

    if MeetingAuthorizationPolicy.can_manage(current_user, meeting):
        return
    raise ForbiddenError(
        "Bạn không có quyền chỉnh sửa hoặc điều hành buổi họp này"
    )


@inject
async def check_meeting_evaluation_permission(
    meeting_id: int,
    current_user: CurrentUser,
    meeting_repo: FromDishka[MeetingRepositoryPort],
) -> None:
    """Allow only assigned trainers of this specific meeting."""
    meeting = await meeting_repo.get_by_id(meeting_id)
    if meeting is None:
        raise EntityNotFoundError(
            "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
        )

    if MeetingAuthorizationPolicy.can_submit_overall_evaluation(current_user, meeting):
        return
    raise ForbiddenError(
        "Chỉ Giảng viên (Trainer) phụ trách buổi học mới có quyền đánh giá buổi học này"
    )


__all__ = [
    "check_meeting_evaluation_permission",
    "check_meeting_ownership",
]
