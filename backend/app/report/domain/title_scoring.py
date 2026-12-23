"""Pure domain SSOT for monthly violation penalties and title assignment.

Framework-free module (no FastAPI, Starlette, SQLAlchemy, or infrastructure imports).
"""

from __future__ import annotations

from collections.abc import Mapping

TITLE_ACTIVE = "Tích cực"
TITLE_NORMAL = "Bình thường"
TITLE_POOR = "Hoạt động kém"
TITLE_INACTIVE = "Chưa hoạt động"

DEFAULT_VIOLATION_PENALTY = 2

VIOLATION_PENALTY_WEIGHTS: Mapping[str, int] = {
    "MEETING_ABSENCE": 5,
    "HOMEWORK_OVERDUE": 3,
    "DUTY_OVERDUE": 3,
    "MEETING_LATE": 2,
    "MEETING_EVAL_OVERDUE": 2,
    "MANUAL": 2,
    "LEGACY_IMPORT": 2,
}

TITLE_SORT_ORDER: Mapping[str, int] = {
    TITLE_ACTIVE: 0,
    TITLE_NORMAL: 1,
    TITLE_POOR: 2,
    TITLE_INACTIVE: 3,
}


def get_violation_penalty(source_type: str | None) -> int:
    """Return penalty points for one active (unwaived) CHARGE violation."""
    if not source_type:
        return DEFAULT_VIOLATION_PENALTY
    return VIOLATION_PENALTY_WEIGHTS.get(
        source_type.upper(), DEFAULT_VIOLATION_PENALTY
    )


def calculate_total_score(
    total_bonus_points: int, violation_penalty_points: int
) -> int:
    """Compute net monthly score from bonus ledger points minus violation penalties."""
    return total_bonus_points - violation_penalty_points


def calculate_monthly_title(
    *,
    total_activity_hours: float,
    total_bonus_points: int,
    late_count: int,
    absent_count: int,
    violation_count: int,
    violation_penalty_points: int | None = None,
) -> str:
    """Compute monthly title using the unified SSOT business rules."""
    if (
        total_activity_hours == 0
        and late_count == 0
        and absent_count == 0
        and total_bonus_points == 0
        and violation_count == 0
    ):
        return TITLE_INACTIVE

    penalty = (
        violation_penalty_points
        if violation_penalty_points is not None
        else (2 * late_count + 5 * absent_count)
    )
    total_score = calculate_total_score(total_bonus_points, penalty)
    if violation_count >= 3:
        return TITLE_POOR
    if total_score > 30:
        return TITLE_ACTIVE
    return TITLE_NORMAL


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
