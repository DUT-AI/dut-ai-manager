"""Ownership/permission dependencies for meeting endpoints."""

from __future__ import annotations

from dishka.integrations.fastapi import FromDishka, inject

from app.core.deps import CurrentUser
from app.core.permissions import MeetingPermission
from app.meeting.application.ports import MeetingRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError, ForbiddenError

_ADMIN_ROLES = frozenset({"admin", "superadmin", "leader", "manager"})


def _is_admin(current_user: CurrentUser) -> bool:
    return any(
        role.lower() in _ADMIN_ROLES for role in (current_user.role_names or [])
    )


@inject
async def check_meeting_ownership(
    meeting_id: int,
    current_user: CurrentUser,
    meeting_repo: FromDishka[MeetingRepositoryPort],
) -> None:
    """Allow Admin/Leader, the creator, or an assigned trainer."""
    if _is_admin(current_user):
        return

    meeting = await meeting_repo.get_by_id(meeting_id)
    if meeting is None:
        raise EntityNotFoundError(
            "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
        )

    actor_id = current_user.id
    is_creator = (
        actor_id is not None
        and meeting.created_by is not None
        and meeting.created_by == actor_id
    )
    is_trainer = actor_id is not None and meeting.is_trainer(actor_id)
    if not (is_creator or is_trainer):
        raise ForbiddenError(
            "Bạn không có quyền chỉnh sửa hoặc điều hành buổi họp này"
        )


@inject
async def check_meeting_evaluation_permission(
    meeting_id: int,
    current_user: CurrentUser,
    meeting_repo: FromDishka[MeetingRepositoryPort],
) -> None:
    """Allow Admin/Leader, Creator, Trainer, or principals with CREATE/UPDATE."""
    if _is_admin(current_user):
        return
    if (
        current_user.has_permission(MeetingPermission.CREATE)
        or current_user.has_permission(MeetingPermission.UPDATE)
    ):
        return

    meeting = await meeting_repo.get_by_id(meeting_id)
    if meeting is None:
        raise EntityNotFoundError(
            "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
        )

    actor_id = current_user.id
    is_trainer = actor_id is not None and meeting.is_trainer(actor_id)
    is_creator = (
        actor_id is not None
        and meeting.created_by is not None
        and meeting.created_by == actor_id
    )
    if not (is_trainer or is_creator):
        raise ForbiddenError("Bạn không có quyền đánh giá buổi học này")


__all__ = [
    "check_meeting_evaluation_permission",
    "check_meeting_ownership",
]
