"""Domain constants for the ``duty`` module."""

# Delay in days before scheduled job checks for overdue cleaning duties.
DUTY_VIOLATION_CHECK_DELAY_DAYS: int = 2

__all__ = ["DUTY_VIOLATION_CHECK_DELAY_DAYS"]
