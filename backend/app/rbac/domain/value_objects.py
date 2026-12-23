"""RBAC domain value objects."""

from enum import StrEnum


class RoleType(StrEnum):
    """Default role names recognised by the system."""

    ADMIN = "admin"  # Chủ nhiệm
    LEADER = "leader"  # Trưởng nhóm
    TEAMMATE = "teammate"  # Thành viên


__all__ = ["RoleType"]
