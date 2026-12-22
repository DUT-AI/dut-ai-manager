"""Domain constants for the meeting module (Phase 4 — violation-free)."""

# End-of-day attendance reconciliation runs for the local (VN) day itself.
MEETING_ATTENDANCE_CHECK_DELAY_DAYS: int = 2

# Deadline in hours after meeting end_time before unsubmitted evaluations are overdue.
MEETING_EVALUATION_DEADLINE_HOURS: int = 24

# Scan window in days to look back for ended meetings when checking evaluations.
MEETING_EVALUATION_SCAN_WINDOW_DAYS: int = 9

__all__ = [
    "MEETING_ATTENDANCE_CHECK_DELAY_DAYS",
    "MEETING_EVALUATION_DEADLINE_HOURS",
    "MEETING_EVALUATION_SCAN_WINDOW_DAYS",
]
