"""Domain constants and enums for the ``violation`` ledger."""

from enum import StrEnum


class ViolationEntryType(StrEnum):
    """Immutable ledger entry kinds."""

    CHARGE = "CHARGE"
    WAIVER = "WAIVER"


class ViolationSourceType(StrEnum):
    """Origin of a violation ledger entry."""

    MANUAL = "MANUAL"
    MEETING_ABSENCE = "MEETING_ABSENCE"
    MEETING_LATE = "MEETING_LATE"
    MEETING_EVAL_OVERDUE = "MEETING_EVAL_OVERDUE"
    HOMEWORK_OVERDUE = "HOMEWORK_OVERDUE"
    DUTY_OVERDUE = "DUTY_OVERDUE"
    ADMIN_WAIVER = "ADMIN_WAIVER"
    LEGACY_IMPORT = "LEGACY_IMPORT"
    LEGACY_WAIVER = "LEGACY_WAIVER"


__all__ = ["ViolationEntryType", "ViolationSourceType"]
