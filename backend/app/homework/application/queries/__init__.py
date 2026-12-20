"""Homework query handlers."""

from app.homework.application.queries.get_homework_detail import (
    GetHomeworkDetailQueryHandler,
)
from app.homework.application.queries.get_homework_submission_status import (
    GetHomeworkSubmissionStatusQueryHandler,
)
from app.homework.application.queries.get_homeworks_paged import (
    GetHomeworksPagedQueryHandler,
)
from app.homework.application.queries.get_my_homework_detail import (
    GetMyHomeworkDetailQueryHandler,
)
from app.homework.application.queries.get_unsubmitted_homework_report import (
    GetUnsubmittedHomeworkReportQueryHandler,
)
from app.homework.application.queries.get_unsubmitted_homeworks_for_user import (
    GetUnsubmittedHomeworksForUserQueryHandler,
)
from app.homework.application.queries.get_user_homework_submissions import (
    GetUserHomeworkSubmissionsQueryHandler,
)
from app.homework.application.queries.get_user_homeworks import (
    GetUserHomeworksQueryHandler,
)
from app.homework.application.queries.search_quiz_lessons import (
    GetQuizLessonCatalogQueryHandler,
    SearchQuizLessonsQueryHandler,
)

__all__ = [
    "GetHomeworkDetailQueryHandler",
    "GetHomeworkSubmissionStatusQueryHandler",
    "GetHomeworksPagedQueryHandler",
    "GetMyHomeworkDetailQueryHandler",
    "GetQuizLessonCatalogQueryHandler",
    "GetUnsubmittedHomeworkReportQueryHandler",
    "GetUnsubmittedHomeworksForUserQueryHandler",
    "GetUserHomeworkSubmissionsQueryHandler",
    "GetUserHomeworksQueryHandler",
    "SearchQuizLessonsQueryHandler",
]
