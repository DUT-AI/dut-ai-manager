"""Homework application layer — CQRS handlers and frozen DTOs."""

from app.homework.application.commands import (
    BackfillHomeworkExercisesCommandHandler,
    CheckOverdueHomeworkCommandHandler,
    CreateHomeworkCommandHandler,
    DeleteHomeworkCommandHandler,
    RecordHomeworkSubmissionCommandHandler,
    RescanAllHomeworksCommandHandler,
    SyncHomeworkFromQuizCommandHandler,
    SyncMyUnsubmittedHomeworksCommandHandler,
    UpdateHomeworkCommandHandler,
)
from app.homework.application.queries import (
    GetHomeworkDetailQueryHandler,
    GetHomeworksPagedQueryHandler,
    GetHomeworkSubmissionStatusQueryHandler,
    GetMyHomeworkDetailQueryHandler,
    GetUnsubmittedHomeworkReportQueryHandler,
    GetUnsubmittedHomeworksForUserQueryHandler,
    GetUserHomeworksQueryHandler,
    GetUserHomeworkSubmissionsQueryHandler,
)

__all__ = [
    "BackfillHomeworkExercisesCommandHandler",
    "CheckOverdueHomeworkCommandHandler",
    "CreateHomeworkCommandHandler",
    "DeleteHomeworkCommandHandler",
    "GetHomeworkDetailQueryHandler",
    "GetHomeworkSubmissionStatusQueryHandler",
    "GetHomeworksPagedQueryHandler",
    "GetMyHomeworkDetailQueryHandler",
    "GetUnsubmittedHomeworkReportQueryHandler",
    "GetUnsubmittedHomeworksForUserQueryHandler",
    "GetUserHomeworkSubmissionsQueryHandler",
    "GetUserHomeworksQueryHandler",
    "RecordHomeworkSubmissionCommandHandler",
    "RescanAllHomeworksCommandHandler",
    "SyncHomeworkFromQuizCommandHandler",
    "SyncMyUnsubmittedHomeworksCommandHandler",
    "UpdateHomeworkCommandHandler",
]
