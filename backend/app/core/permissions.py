"""Code-first Permission Catalog — single source of truth for RBAC permissions."""

from __future__ import annotations

from enum import StrEnum
from typing import NamedTuple


class PermissionSpec(NamedTuple):
    """Immutable metadata for one permission in the catalog."""

    code: str
    resource: str
    action: str
    description: str


class AccountPermission(StrEnum):
    CREATE = "account:create"
    READ = "account:read"
    UPDATE = "account:update"
    DELETE = "account:delete"


class RolePermission(StrEnum):
    CREATE = "role:create"
    READ = "role:read"
    UPDATE = "role:update"
    DELETE = "role:delete"


class UserPermission(StrEnum):
    CREATE = "user:create"
    READ = "user:read"
    UPDATE = "user:update"
    DELETE = "user:delete"


class TeamPermission(StrEnum):
    CREATE = "team:create"
    READ = "team:read"
    UPDATE = "team:update"
    DELETE = "team:delete"


class TeamMemberPermission(StrEnum):
    CREATE = "team_member:create"
    READ = "team_member:read"
    UPDATE = "team_member:update"
    DELETE = "team_member:delete"


class MeetingPermission(StrEnum):
    CREATE = "meeting:create"
    READ = "meeting:read"
    UPDATE = "meeting:update"
    DELETE = "meeting:delete"
    CHECK_IN = "meeting:check_in"
    MANAGE = "meeting:manage"


class HomeworkPermission(StrEnum):
    CREATE = "homework:create"
    READ = "homework:read"
    UPDATE = "homework:update"
    DELETE = "homework:delete"
    MANAGE = "homework:manage"


class DutyPermission(StrEnum):
    CREATE = "duty:create"
    READ = "duty:read"
    UPDATE = "duty:update"
    DELETE = "duty:delete"
    SUBMIT = "duty:submit"
    MANAGE = "duty:manage"


class PermissionRequestPermission(StrEnum):
    CREATE = "permission_request:create"
    READ = "permission_request:read"
    UPDATE = "permission_request:update"
    DELETE = "permission_request:delete"
    READ_ALL = "permission_request:read_all"
    MANAGE = "permission_request:manage"


class ViolationPermission(StrEnum):
    CREATE = "violation:create"
    READ = "violation:read"
    UPDATE = "violation:update"
    DELETE = "violation:delete"
    READ_ALL = "violation:read_all"


class BonusPointPermission(StrEnum):
    CREATE = "bonus_point:create"
    READ = "bonus_point:read"
    UPDATE = "bonus_point:update"
    DELETE = "bonus_point:delete"
    READ_ALL = "bonus_point:read_all"


class BillingPermission(StrEnum):
    CREATE = "billing:create"
    READ = "billing:read"
    UPDATE = "billing:update"
    DELETE = "billing:delete"
    MY_INVOICES = "billing:my_invoices"
    READ_ALL = "billing:read_all"


class ExpensePermission(StrEnum):
    CREATE = "expense:create"
    READ = "expense:read"
    UPDATE = "expense:update"
    DELETE = "expense:delete"
    READ_ALL = "expense:read_all"


class ReportPermission(StrEnum):
    READ_ALL = "report:read_all"


def get_permission_catalog() -> tuple[PermissionSpec, ...]:
    """Return the immutable, ordered Permission Catalog SSOT."""
    return (
        PermissionSpec(
            AccountPermission.CREATE.value,
            "account",
            "create",
            "Quản lý tài khoản đăng nhập",
        ),
        PermissionSpec(
            AccountPermission.READ.value,
            "account",
            "read",
            "Đọc thông tin tài khoản đăng nhập",
        ),
        PermissionSpec(
            AccountPermission.UPDATE.value,
            "account",
            "update",
            "Cập nhật tài khoản đăng nhập",
        ),
        PermissionSpec(
            AccountPermission.DELETE.value,
            "account",
            "delete",
            "Xóa tài khoản đăng nhập",
        ),
        PermissionSpec(
            RolePermission.CREATE.value,
            "role",
            "create",
            "Tạo vai trò",
        ),
        PermissionSpec(
            RolePermission.READ.value,
            "role",
            "read",
            "Đọc danh mục quyền và vai trò",
        ),
        PermissionSpec(
            RolePermission.UPDATE.value,
            "role",
            "update",
            "Cập nhật vai trò và quyền hạn",
        ),
        PermissionSpec(
            RolePermission.DELETE.value,
            "role",
            "delete",
            "Xóa vai trò tùy chỉnh",
        ),
        PermissionSpec(
            UserPermission.CREATE.value,
            "user",
            "create",
            "Tạo hồ sơ thành viên",
        ),
        PermissionSpec(
            UserPermission.READ.value,
            "user",
            "read",
            "Đọc hồ sơ thành viên",
        ),
        PermissionSpec(
            UserPermission.UPDATE.value,
            "user",
            "update",
            "Cập nhật hồ sơ thành viên",
        ),
        PermissionSpec(
            UserPermission.DELETE.value,
            "user",
            "delete",
            "Xóa hồ sơ thành viên",
        ),
        PermissionSpec(
            TeamPermission.CREATE.value,
            "team",
            "create",
            "Tạo đội nhóm",
        ),
        PermissionSpec(
            TeamPermission.READ.value,
            "team",
            "read",
            "Đọc thông tin đội nhóm",
        ),
        PermissionSpec(
            TeamPermission.UPDATE.value,
            "team",
            "update",
            "Cập nhật đội nhóm",
        ),
        PermissionSpec(
            TeamPermission.DELETE.value,
            "team",
            "delete",
            "Xóa đội nhóm",
        ),
        PermissionSpec(
            TeamMemberPermission.CREATE.value,
            "team_member",
            "create",
            "Thêm thành viên vào đội nhóm",
        ),
        PermissionSpec(
            TeamMemberPermission.READ.value,
            "team_member",
            "read",
            "Đọc thành viên đội nhóm",
        ),
        PermissionSpec(
            TeamMemberPermission.UPDATE.value,
            "team_member",
            "update",
            "Cập nhật thành viên đội nhóm",
        ),
        PermissionSpec(
            TeamMemberPermission.DELETE.value,
            "team_member",
            "delete",
            "Xóa thành viên đội nhóm",
        ),
        PermissionSpec(
            MeetingPermission.CREATE.value,
            "meeting",
            "create",
            "Tạo buổi sinh hoạt",
        ),
        PermissionSpec(
            MeetingPermission.READ.value,
            "meeting",
            "read",
            "Đọc thông tin buổi sinh hoạt",
        ),
        PermissionSpec(
            MeetingPermission.UPDATE.value,
            "meeting",
            "update",
            "Cập nhật buổi sinh hoạt",
        ),
        PermissionSpec(
            MeetingPermission.DELETE.value,
            "meeting",
            "delete",
            "Xóa buổi sinh hoạt",
        ),
        PermissionSpec(
            MeetingPermission.CHECK_IN.value,
            "meeting",
            "check_in",
            "Điểm danh tham gia buổi sinh hoạt",
        ),
        PermissionSpec(
            MeetingPermission.MANAGE.value,
            "meeting",
            "manage",
            "Quản lý toàn bộ buổi họp và đánh giá",
        ),
        PermissionSpec(
            HomeworkPermission.CREATE.value,
            "homework",
            "create",
            "Tạo bài tập",
        ),
        PermissionSpec(
            HomeworkPermission.READ.value,
            "homework",
            "read",
            "Đọc thông tin bài tập",
        ),
        PermissionSpec(
            HomeworkPermission.UPDATE.value,
            "homework",
            "update",
            "Cập nhật bài tập",
        ),
        PermissionSpec(
            HomeworkPermission.DELETE.value,
            "homework",
            "delete",
            "Xóa bài tập",
        ),
        PermissionSpec(
            HomeworkPermission.MANAGE.value,
            "homework",
            "manage",
            "Quản lý và chấm/xem bài tập của tất cả thành viên",
        ),
        PermissionSpec(
            DutyPermission.CREATE.value,
            "duty",
            "create",
            "Tạo ca trực nhật",
        ),
        PermissionSpec(
            DutyPermission.READ.value,
            "duty",
            "read",
            "Đọc thông tin ca trực nhật",
        ),
        PermissionSpec(
            DutyPermission.UPDATE.value,
            "duty",
            "update",
            "Cập nhật ca trực nhật",
        ),
        PermissionSpec(
            DutyPermission.DELETE.value,
            "duty",
            "delete",
            "Xóa ca trực nhật",
        ),
        PermissionSpec(
            DutyPermission.SUBMIT.value,
            "duty",
            "submit",
            "Nộp minh chứng ca trực nhật",
        ),
        PermissionSpec(
            DutyPermission.MANAGE.value,
            "duty",
            "manage",
            "Quản lý toàn bộ lịch trực nhật và nộp hộ minh chứng",
        ),
        PermissionSpec(
            PermissionRequestPermission.CREATE.value,
            "permission_request",
            "create",
            "Gửi đơn xin phép",
        ),
        PermissionSpec(
            PermissionRequestPermission.READ.value,
            "permission_request",
            "read",
            "Đọc đơn xin phép của bản thân",
        ),
        PermissionSpec(
            PermissionRequestPermission.UPDATE.value,
            "permission_request",
            "update",
            "Cập nhật đơn xin phép",
        ),
        PermissionSpec(
            PermissionRequestPermission.DELETE.value,
            "permission_request",
            "delete",
            "Xóa đơn xin phép",
        ),
        PermissionSpec(
            PermissionRequestPermission.READ_ALL.value,
            "permission_request",
            "read_all",
            "Xem đơn xin phép của tất cả thành viên",
        ),
        PermissionSpec(
            PermissionRequestPermission.MANAGE.value,
            "permission_request",
            "manage",
            "Duyệt, từ chối và hủy đơn xin phép của tất cả thành viên",
        ),
        PermissionSpec(
            ViolationPermission.CREATE.value,
            "violation",
            "create",
            "Ghi nhận vi phạm",
        ),
        PermissionSpec(
            ViolationPermission.READ.value,
            "violation",
            "read",
            "Đọc vi phạm của bản thân",
        ),
        PermissionSpec(
            ViolationPermission.UPDATE.value,
            "violation",
            "update",
            "Gỡ phạt vi phạm",
        ),
        PermissionSpec(
            ViolationPermission.DELETE.value,
            "violation",
            "delete",
            "Xóa vi phạm",
        ),
        PermissionSpec(
            ViolationPermission.READ_ALL.value,
            "violation",
            "read_all",
            "Xem sổ cái vi phạm của tất cả thành viên",
        ),
        PermissionSpec(
            BonusPointPermission.CREATE.value,
            "bonus_point",
            "create",
            "Cộng điểm thưởng",
        ),
        PermissionSpec(
            BonusPointPermission.READ.value,
            "bonus_point",
            "read",
            "Đọc điểm thưởng của bản thân",
        ),
        PermissionSpec(
            BonusPointPermission.UPDATE.value,
            "bonus_point",
            "update",
            "Hoàn tác điểm thưởng",
        ),
        PermissionSpec(
            BonusPointPermission.DELETE.value,
            "bonus_point",
            "delete",
            "Xóa điểm thưởng",
        ),
        PermissionSpec(
            BonusPointPermission.READ_ALL.value,
            "bonus_point",
            "read_all",
            "Xem sổ cái điểm thưởng của tất cả thành viên",
        ),
        PermissionSpec(
            BillingPermission.CREATE.value,
            "billing",
            "create",
            "Tạo hóa đơn",
        ),
        PermissionSpec(
            BillingPermission.READ.value,
            "billing",
            "read",
            "Đọc hóa đơn",
        ),
        PermissionSpec(
            BillingPermission.UPDATE.value,
            "billing",
            "update",
            "Cập nhật hóa đơn",
        ),
        PermissionSpec(
            BillingPermission.DELETE.value,
            "billing",
            "delete",
            "Xóa hóa đơn",
        ),
        PermissionSpec(
            BillingPermission.MY_INVOICES.value,
            "billing",
            "my_invoices",
            "Xem hóa đơn của bản thân",
        ),
        PermissionSpec(
            BillingPermission.READ_ALL.value,
            "billing",
            "read_all",
            "Xem hóa đơn của tất cả thành viên",
        ),
        PermissionSpec(
            ExpensePermission.CREATE.value,
            "expense",
            "create",
            "Tạo chi tiêu",
        ),
        PermissionSpec(
            ExpensePermission.READ.value,
            "expense",
            "read",
            "Đọc chi tiêu",
        ),
        PermissionSpec(
            ExpensePermission.UPDATE.value,
            "expense",
            "update",
            "Cập nhật chi tiêu",
        ),
        PermissionSpec(
            ExpensePermission.DELETE.value,
            "expense",
            "delete",
            "Xóa chi tiêu",
        ),
        PermissionSpec(
            ExpensePermission.READ_ALL.value,
            "expense",
            "read_all",
            "Xem chi tiêu của toàn CLB",
        ),
        PermissionSpec(
            ReportPermission.READ_ALL.value,
            "report",
            "read_all",
            "Xem báo cáo tổng hợp và báo cáo của thành viên khác",
        ),
    )


__all__ = [
    "AccountPermission",
    "BonusPointPermission",
    "BillingPermission",
    "DutyPermission",
    "ExpensePermission",
    "HomeworkPermission",
    "MeetingPermission",
    "PermissionRequestPermission",
    "PermissionSpec",
    "ReportPermission",
    "RolePermission",
    "TeamMemberPermission",
    "TeamPermission",
    "UserPermission",
    "ViolationPermission",
    "get_permission_catalog",
]
