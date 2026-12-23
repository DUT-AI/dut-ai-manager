"""Shared guards, mappers and timezone used by the report read models."""

from __future__ import annotations

from zoneinfo import ZoneInfo

from app.core.permissions import ReportPermission
from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import ForbiddenError
from app.user.contracts import UserSummaryDto

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def require_manager(principal: AuthPrincipal) -> None:
    if not principal.has_permission(ReportPermission.READ_ALL):
        raise ForbiddenError("Bạn không có quyền xem báo cáo tổng hợp")


def require_self_or_manager(principal: AuthPrincipal, user_id: int) -> None:
    principal.require_user_resource_access(
        user_id,
        manage_permission=ReportPermission.READ_ALL,
        message="Bạn không có quyền xem dữ liệu của người dùng khác",
    )


def user_summary_from_row(row) -> UserSummaryDto:
    status = str(row[5])
    is_deleted = bool(row[6])
    return UserSummaryDto(
        id=int(row[0]),
        name=str(row[1]),
        email=str(row[2]),
        avatar_url=str(row[3]) if row[3] is not None else None,
        timezone=str(row[4]),
        is_active=status == "ACTIVE" and not is_deleted,
    )


__all__ = [
    "require_manager",
    "require_self_or_manager",
    "user_summary_from_row",
]
