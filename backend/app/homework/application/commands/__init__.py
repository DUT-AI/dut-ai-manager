"""Homework command handlers."""

from app.homework.application.commands.backfill_homework_exercises import (
    BackfillHomeworkExercisesCommandHandler,
)
from app.homework.application.commands.check_overdue_homework import (
    CheckOverdueHomeworkCommandHandler,
)
from app.homework.application.commands.create_homework import (
    CreateHomeworkCommandHandler,
)
from app.homework.application.commands.delete_homework import (
    DeleteHomeworkCommandHandler,
)
from app.homework.application.commands.reconcile_active_homeworks import (
    ReconcileActiveHomeworksCommandHandler,
)
from app.homework.application.commands.record_submission import (
    RecordHomeworkSubmissionCommandHandler,
)
from app.homework.application.commands.rescan_all_homeworks import (
    RescanAllHomeworksCommandHandler,
)
from app.homework.application.commands.sync_homework import (
    SyncHomeworkFromQuizCommandHandler,
)
from app.homework.application.commands.sync_my_unsubmitted_homeworks import (
    SyncMyUnsubmittedHomeworksCommandHandler,
)
from app.homework.application.commands.update_homework import (
    UpdateHomeworkCommandHandler,
)

__all__ = [
    "BackfillHomeworkExercisesCommandHandler",
    "CheckOverdueHomeworkCommandHandler",
    "CreateHomeworkCommandHandler",
    "DeleteHomeworkCommandHandler",
    "ReconcileActiveHomeworksCommandHandler",
    "RecordHomeworkSubmissionCommandHandler",
    "RescanAllHomeworksCommandHandler",
    "SyncHomeworkFromQuizCommandHandler",
    "SyncMyUnsubmittedHomeworksCommandHandler",
    "UpdateHomeworkCommandHandler",
]
