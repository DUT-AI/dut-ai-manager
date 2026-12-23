"""Pure domain rules for the ``report`` module."""

from .title_scoring import (
    DEFAULT_VIOLATION_PENALTY,
    TITLE_ACTIVE,
    TITLE_INACTIVE,
    TITLE_NORMAL,
    TITLE_POOR,
    TITLE_SORT_ORDER,
    VIOLATION_PENALTY_WEIGHTS,
    calculate_monthly_title,
    calculate_total_score,
    get_violation_penalty,
)

__all__ = [
    "DEFAULT_VIOLATION_PENALTY",
    "TITLE_ACTIVE",
    "TITLE_INACTIVE",
    "TITLE_NORMAL",
    "TITLE_POOR",
    "TITLE_SORT_ORDER",
    "VIOLATION_PENALTY_WEIGHTS",
    "calculate_monthly_title",
    "calculate_total_score",
    "get_violation_penalty",
]
