"""Pure value objects for the ``bonus_point`` ledger."""

from enum import StrEnum


class BonusEntryType(StrEnum):
    """Immutable ledger entry kinds."""

    AWARD = "AWARD"
    REVERSAL = "REVERSAL"


class BonusSourceType(StrEnum):
    """Origin of a bonus ledger entry."""

    MANUAL = "MANUAL"
    ACTIVITY_CALCULATION = "ACTIVITY_CALCULATION"
    ADMIN_REVERSAL = "ADMIN_REVERSAL"
    LEGACY_IMPORT = "LEGACY_IMPORT"


__all__ = ["BonusEntryType", "BonusSourceType"]
