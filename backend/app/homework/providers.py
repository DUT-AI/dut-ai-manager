"""Dishka provider for the ``homework`` module (Tier 4)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.application.commands import (
    BackfillHomeworkExercisesCommandHandler,
    CheckOverdueHomeworkCommandHandler,
    CreateHomeworkCommandHandler,
    DeleteHomeworkCommandHandler,
    ReconcileActiveHomeworksCommandHandler,
    RecordHomeworkSubmissionCommandHandler,
    RescanAllHomeworksCommandHandler,
    SyncHomeworkFromQuizCommandHandler,
    SyncMyUnsubmittedHomeworksCommandHandler,
    UpdateHomeworkCommandHandler,
)
from app.homework.application.event_handlers import (
    OnHomeworkAssignedNotificationHandler,
)
from app.homework.application.queries import (
    GetHomeworkDetailQueryHandler,
    GetHomeworksPagedQueryHandler,
    GetHomeworkSubmissionStatusQueryHandler,
    GetMyHomeworkDetailQueryHandler,
    GetQuizLessonCatalogQueryHandler,
    GetUnsubmittedHomeworkReportQueryHandler,
    GetUnsubmittedHomeworksForUserQueryHandler,
    GetUserHomeworksQueryHandler,
    GetUserHomeworkSubmissionsQueryHandler,
    SearchQuizLessonsQueryHandler,
)
from app.homework.contracts import HomeworkDeadlinePort, HomeworkQueryPort
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.infrastructure.homework_assignee_repository import (
    HomeworkAssigneeRepository,
)
from app.homework.infrastructure.homework_exercise_repository import (
    HomeworkExerciseRepository,
)
from app.homework.infrastructure.homework_repository import HomeworkRepository
from app.homework.infrastructure.homework_submission_repository import (
    HomeworkSubmissionRepository,
)
from app.homework.infrastructure.ports_impl import (
    SqlHomeworkDeadlinePort,
    SqlHomeworkQueryPort,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.user.contracts import UserQueryPort


class HomeworkProvider(Provider):
    """Wires homework repositories, ports, Quiz client and CQRS handlers."""

    @provide(scope=Scope.APP)
    def quiz_api_client(self) -> QuizApiClient:
        return QuizApiClient()

    @provide(scope=Scope.REQUEST)
    def homework_repository(self, session: AsyncSession) -> HomeworkRepository:
        return HomeworkRepository(session)

    @provide(scope=Scope.REQUEST)
    def homework_repository_port(
        self, repository: HomeworkRepository
    ) -> HomeworkRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def homework_assignee_repository(
        self, session: AsyncSession
    ) -> HomeworkAssigneeRepository:
        return HomeworkAssigneeRepository(session)

    @provide(scope=Scope.REQUEST)
    def homework_assignee_repository_port(
        self, repository: HomeworkAssigneeRepository
    ) -> HomeworkAssigneeRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def homework_exercise_repository(
        self, session: AsyncSession
    ) -> HomeworkExerciseRepository:
        return HomeworkExerciseRepository(session)

    @provide(scope=Scope.REQUEST)
    def homework_exercise_repository_port(
        self, repository: HomeworkExerciseRepository
    ) -> HomeworkExerciseRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def homework_submission_repository(
        self, session: AsyncSession
    ) -> HomeworkSubmissionRepository:
        return HomeworkSubmissionRepository(session)

    @provide(scope=Scope.REQUEST)
    def homework_submission_repository_port(
        self, repository: HomeworkSubmissionRepository
    ) -> HomeworkSubmissionRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_homework_query_port(
        self, session: AsyncSession
    ) -> SqlHomeworkQueryPort:
        return SqlHomeworkQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def homework_query_port(
        self, port: SqlHomeworkQueryPort
    ) -> HomeworkQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def sql_homework_deadline_port(
        self, uow: AsyncUnitOfWork, session: AsyncSession
    ) -> SqlHomeworkDeadlinePort:
        return SqlHomeworkDeadlinePort(uow, session)

    @provide(scope=Scope.REQUEST)
    def homework_deadline_port(
        self, port: SqlHomeworkDeadlinePort
    ) -> HomeworkDeadlinePort:
        return port

    @provide(scope=Scope.REQUEST)
    def create_homework_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        quiz_api: QuizApiClient,
        uow: AsyncUnitOfWork,
    ) -> CreateHomeworkCommandHandler:
        return CreateHomeworkCommandHandler(
            homework_repo, assignee_repo, exercise_repo, quiz_api, uow
        )

    @provide(scope=Scope.REQUEST)
    def update_homework_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        quiz_api: QuizApiClient,
        uow: AsyncUnitOfWork,
    ) -> UpdateHomeworkCommandHandler:
        return UpdateHomeworkCommandHandler(
            homework_repo, assignee_repo, exercise_repo, quiz_api, uow
        )

    @provide(scope=Scope.REQUEST)
    def delete_homework_handler(
        self, homework_repo: HomeworkRepositoryPort, uow: AsyncUnitOfWork
    ) -> DeleteHomeworkCommandHandler:
        return DeleteHomeworkCommandHandler(homework_repo, uow)

    @provide(scope=Scope.REQUEST)
    def record_homework_submission_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> RecordHomeworkSubmissionCommandHandler:
        return RecordHomeworkSubmissionCommandHandler(
            homework_repo, submission_repo, uow
        )

    @provide(scope=Scope.REQUEST)
    def sync_homework_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        quiz_api: QuizApiClient,
        uow: AsyncUnitOfWork,
    ) -> SyncHomeworkFromQuizCommandHandler:
        return SyncHomeworkFromQuizCommandHandler(
            homework_repo, submission_repo, exercise_repo, quiz_api, uow
        )

    @provide(scope=Scope.REQUEST)
    def sync_my_unsubmitted_homeworks_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        sync_homework: SyncHomeworkFromQuizCommandHandler,
    ) -> SyncMyUnsubmittedHomeworksCommandHandler:
        return SyncMyUnsubmittedHomeworksCommandHandler(
            homework_repo,
            submission_repo,
            assignee_repo,
            exercise_repo,
            sync_homework,
        )

    @provide(scope=Scope.REQUEST)
    def rescan_all_homeworks_handler(
        self,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        check_overdue: CheckOverdueHomeworkCommandHandler,
    ) -> RescanAllHomeworksCommandHandler:
        return RescanAllHomeworksCommandHandler(assignee_repo, check_overdue)

    @provide(scope=Scope.REQUEST)
    def backfill_homework_exercises_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        sync_homework: SyncHomeworkFromQuizCommandHandler,
    ) -> BackfillHomeworkExercisesCommandHandler:
        return BackfillHomeworkExercisesCommandHandler(
            homework_repo, sync_homework
        )

    @provide(scope=Scope.REQUEST)
    def reconcile_active_homeworks_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        sync_homework: SyncHomeworkFromQuizCommandHandler,
    ) -> ReconcileActiveHomeworksCommandHandler:
        return ReconcileActiveHomeworksCommandHandler(
            homework_repo, sync_homework
        )

    @provide(scope=Scope.REQUEST)
    def check_overdue_homework_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        uow: AsyncUnitOfWork,
        sync_homework: SyncHomeworkFromQuizCommandHandler,
    ) -> CheckOverdueHomeworkCommandHandler:
        return CheckOverdueHomeworkCommandHandler(
            homework_repo,
            submission_repo,
            assignee_repo,
            exercise_repo,
            uow,
            sync_homework=sync_homework,
        )

    @provide(scope=Scope.REQUEST)
    def get_homeworks_paged_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
    ) -> GetHomeworksPagedQueryHandler:
        return GetHomeworksPagedQueryHandler(homework_repo, assignee_repo)

    @provide(scope=Scope.REQUEST)
    def get_homework_detail_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
    ) -> GetHomeworkDetailQueryHandler:
        return GetHomeworkDetailQueryHandler(
            homework_repo, assignee_repo, exercise_repo
        )

    @provide(scope=Scope.REQUEST)
    def get_my_homework_detail_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
    ) -> GetMyHomeworkDetailQueryHandler:
        return GetMyHomeworkDetailQueryHandler(
            homework_repo, submission_repo, assignee_repo, exercise_repo
        )

    @provide(scope=Scope.REQUEST)
    def get_user_homeworks_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
    ) -> GetUserHomeworksQueryHandler:
        return GetUserHomeworksQueryHandler(
            homework_repo, submission_repo, assignee_repo, exercise_repo
        )

    @provide(scope=Scope.REQUEST)
    def get_homework_submission_status_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        user_query: UserQueryPort,
    ) -> GetHomeworkSubmissionStatusQueryHandler:
        return GetHomeworkSubmissionStatusQueryHandler(
            homework_repo, submission_repo, assignee_repo, exercise_repo, user_query
        )

    @provide(scope=Scope.REQUEST)
    def get_user_homework_submissions_handler(
        self, submission_repo: HomeworkSubmissionRepositoryPort
    ) -> GetUserHomeworkSubmissionsQueryHandler:
        return GetUserHomeworkSubmissionsQueryHandler(submission_repo)

    @provide(scope=Scope.REQUEST)
    def get_unsubmitted_homeworks_for_user_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
    ) -> GetUnsubmittedHomeworksForUserQueryHandler:
        return GetUnsubmittedHomeworksForUserQueryHandler(
            homework_repo, submission_repo, assignee_repo, exercise_repo
        )

    @provide(scope=Scope.REQUEST)
    def get_unsubmitted_homework_report_handler(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        user_query: UserQueryPort,
    ) -> GetUnsubmittedHomeworkReportQueryHandler:
        return GetUnsubmittedHomeworkReportQueryHandler(
            homework_repo, submission_repo, assignee_repo, exercise_repo, user_query
        )

    @provide(scope=Scope.REQUEST)
    def search_quiz_lessons_handler(
        self, quiz_api: QuizApiClient
    ) -> SearchQuizLessonsQueryHandler:
        return SearchQuizLessonsQueryHandler(quiz_api)

    @provide(scope=Scope.REQUEST)
    def get_quiz_lesson_catalog_handler(
        self, quiz_api: QuizApiClient
    ) -> GetQuizLessonCatalogQueryHandler:
        return GetQuizLessonCatalogQueryHandler(quiz_api)

    @provide(scope=Scope.REQUEST)
    def on_homework_assigned_notification_handler(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> OnHomeworkAssignedNotificationHandler:
        return OnHomeworkAssignedNotificationHandler(user_query, dispatcher)


__all__ = ["HomeworkProvider"]
