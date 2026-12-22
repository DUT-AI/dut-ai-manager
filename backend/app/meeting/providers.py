"""Dishka provider for the ``meeting`` module (Tier 4)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.meeting.application.commands import (
    BatchCheckInCommandHandler,
    CheckEvaluationDeadlineCommandHandler,
    CheckInCommandHandler,
    CheckInWithCardCommandHandler,
    CheckMeetingAttendanceCommandHandler,
    CheckOutCommandHandler,
    CreateMeetingCommandHandler,
    DeleteMeetingCommandHandler,
    SubmitMeetingOverallEvaluationCommandHandler,
    SubmitTraineeEvaluationCommandHandler,
    UpdateMeetingCommandHandler,
    UpdateParticipantStatusCommandHandler,
)
from app.meeting.application.event_handlers import (
    OnMeetingCreatedNotificationHandler,
)
from app.meeting.application.ports import (
    MeetingEvaluationRepositoryPort,
    MeetingOverallEvaluationRepositoryPort,
    MeetingRepositoryPort,
    ParticipantRepositoryPort,
)
from app.meeting.application.queries import (
    CalculateCurrentCapacityQueryHandler,
    GetMeetingByIdQueryHandler,
    GetMeetingEvaluationSummaryQueryHandler,
    GetMeetingOverallEvaluationQueryHandler,
    GetMyEvaluationResultQueryHandler,
    GetMySubmittedEvaluationQueryHandler,
    GetUpcomingMeetingsWithSeatsQueryHandler,
    ListMeetingsQueryHandler,
)
from app.meeting.application.sse_broker import SseBroker
from app.meeting.contracts import MeetingEnrollmentPort, MeetingQueryPort
from app.meeting.infrastructure.ports_impl import (
    SqlMeetingEnrollmentPort,
    SqlMeetingQueryPort,
)
from app.meeting.infrastructure.repositories import (
    AsyncMeetingEvaluationRepository,
    AsyncMeetingOverallEvaluationRepository,
    AsyncMeetingRepository,
    AsyncParticipantRepository,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.minio_service import MinioService
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.shared.infrastructure.tts_service import TTSService
from app.user.contracts import UserQueryPort


class MeetingProvider(Provider):
    """Wires meeting repositories, ports, SSE broker and CQRS handlers."""

    @provide(scope=Scope.APP)
    def sse_broker(self) -> SseBroker:
        return SseBroker()

    @provide(scope=Scope.REQUEST)
    def meeting_repository(self, session: AsyncSession) -> AsyncMeetingRepository:
        return AsyncMeetingRepository(session)

    @provide(scope=Scope.REQUEST)
    def meeting_repository_port(
        self, repository: AsyncMeetingRepository
    ) -> MeetingRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def participant_repository(
        self, session: AsyncSession
    ) -> AsyncParticipantRepository:
        return AsyncParticipantRepository(session)

    @provide(scope=Scope.REQUEST)
    def participant_repository_port(
        self, repository: AsyncParticipantRepository
    ) -> ParticipantRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def meeting_evaluation_repository(
        self, session: AsyncSession
    ) -> AsyncMeetingEvaluationRepository:
        return AsyncMeetingEvaluationRepository(session)

    @provide(scope=Scope.REQUEST)
    def meeting_evaluation_repository_port(
        self, repository: AsyncMeetingEvaluationRepository
    ) -> MeetingEvaluationRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def meeting_overall_evaluation_repository(
        self, session: AsyncSession
    ) -> AsyncMeetingOverallEvaluationRepository:
        return AsyncMeetingOverallEvaluationRepository(session)

    @provide(scope=Scope.REQUEST)
    def meeting_overall_evaluation_repository_port(
        self, repository: AsyncMeetingOverallEvaluationRepository
    ) -> MeetingOverallEvaluationRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_meeting_query_port(self, session: AsyncSession) -> SqlMeetingQueryPort:
        return SqlMeetingQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def meeting_query_port(
        self, port: SqlMeetingQueryPort
    ) -> MeetingQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def sql_meeting_enrollment_port(
        self, session: AsyncSession, uow: AsyncUnitOfWork
    ) -> SqlMeetingEnrollmentPort:
        return SqlMeetingEnrollmentPort(session, uow)

    @provide(scope=Scope.REQUEST)
    def meeting_enrollment_port(
        self, port: SqlMeetingEnrollmentPort
    ) -> MeetingEnrollmentPort:
        return port

    @provide(scope=Scope.REQUEST)
    def create_meeting_handler(
        self,
        repository: MeetingRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> CreateMeetingCommandHandler:
        return CreateMeetingCommandHandler(repository, uow, user_query)

    @provide(scope=Scope.REQUEST)
    def update_meeting_handler(
        self,
        repository: MeetingRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> UpdateMeetingCommandHandler:
        return UpdateMeetingCommandHandler(repository, uow, user_query)

    @provide(scope=Scope.REQUEST)
    def delete_meeting_handler(
        self, repository: MeetingRepositoryPort, uow: AsyncUnitOfWork
    ) -> DeleteMeetingCommandHandler:
        return DeleteMeetingCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def check_in_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        minio_service: MinioService,
        user_query: UserQueryPort,
        sse_broker: SseBroker,
    ) -> CheckInCommandHandler:
        return CheckInCommandHandler(
            meeting_repo,
            participant_repo,
            uow,
            minio_service,
            user_query,
            sse_broker,
        )

    @provide(scope=Scope.REQUEST)
    def check_in_with_card_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        tts_service: TTSService,
        minio_service: MinioService,
        sse_broker: SseBroker,
    ) -> CheckInWithCardCommandHandler:
        return CheckInWithCardCommandHandler(
            meeting_repo,
            participant_repo,
            uow,
            user_query,
            tts_service,
            minio_service,
            sse_broker,
        )

    @provide(scope=Scope.REQUEST)
    def check_out_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        sse_broker: SseBroker,
    ) -> CheckOutCommandHandler:
        return CheckOutCommandHandler(
            meeting_repo, participant_repo, uow, user_query, sse_broker
        )

    @provide(scope=Scope.REQUEST)
    def batch_check_in_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> BatchCheckInCommandHandler:
        return BatchCheckInCommandHandler(meeting_repo, uow, user_query)

    @provide(scope=Scope.REQUEST)
    def update_participant_status_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> UpdateParticipantStatusCommandHandler:
        return UpdateParticipantStatusCommandHandler(
            meeting_repo, participant_repo, uow, user_query
        )

    @provide(scope=Scope.REQUEST)
    def submit_trainee_evaluation_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> SubmitTraineeEvaluationCommandHandler:
        return SubmitTraineeEvaluationCommandHandler(
            meeting_repo, evaluation_repo, uow, user_query
        )

    @provide(scope=Scope.REQUEST)
    def submit_meeting_overall_evaluation_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> SubmitMeetingOverallEvaluationCommandHandler:
        return SubmitMeetingOverallEvaluationCommandHandler(
            meeting_repo, overall_eval_repo, uow, user_query
        )

    @provide(scope=Scope.REQUEST)
    def check_meeting_attendance_handler(
        self, meeting_repo: MeetingRepositoryPort, uow: AsyncUnitOfWork
    ) -> CheckMeetingAttendanceCommandHandler:
        return CheckMeetingAttendanceCommandHandler(meeting_repo, uow)

    @provide(scope=Scope.REQUEST)
    def check_evaluation_deadline_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> CheckEvaluationDeadlineCommandHandler:
        return CheckEvaluationDeadlineCommandHandler(
            meeting_repo, evaluation_repo, overall_eval_repo, uow
        )

    @provide(scope=Scope.REQUEST)
    def list_meetings_handler(
        self, meeting_repo: MeetingRepositoryPort, user_query: UserQueryPort
    ) -> ListMeetingsQueryHandler:
        return ListMeetingsQueryHandler(meeting_repo, user_query)

    @provide(scope=Scope.REQUEST)
    def get_meeting_by_id_handler(
        self, meeting_repo: MeetingRepositoryPort, user_query: UserQueryPort
    ) -> GetMeetingByIdQueryHandler:
        return GetMeetingByIdQueryHandler(meeting_repo, user_query)

    @provide(scope=Scope.REQUEST)
    def get_upcoming_meetings_handler(
        self, meeting_repo: MeetingRepositoryPort
    ) -> GetUpcomingMeetingsWithSeatsQueryHandler:
        return GetUpcomingMeetingsWithSeatsQueryHandler(meeting_repo)

    @provide(scope=Scope.REQUEST)
    def calculate_current_capacity_handler(
        self, meeting_repo: MeetingRepositoryPort
    ) -> CalculateCurrentCapacityQueryHandler:
        return CalculateCurrentCapacityQueryHandler(meeting_repo)

    @provide(scope=Scope.REQUEST)
    def get_meeting_evaluation_summary_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        user_query: UserQueryPort,
    ) -> GetMeetingEvaluationSummaryQueryHandler:
        return GetMeetingEvaluationSummaryQueryHandler(
            meeting_repo, evaluation_repo, overall_eval_repo, user_query
        )

    @provide(scope=Scope.REQUEST)
    def get_meeting_overall_evaluation_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        overall_eval_repo: MeetingOverallEvaluationRepositoryPort,
        user_query: UserQueryPort,
    ) -> GetMeetingOverallEvaluationQueryHandler:
        return GetMeetingOverallEvaluationQueryHandler(
            meeting_repo, overall_eval_repo, user_query
        )

    @provide(scope=Scope.REQUEST)
    def get_my_evaluation_result_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        user_query: UserQueryPort,
    ) -> GetMyEvaluationResultQueryHandler:
        return GetMyEvaluationResultQueryHandler(
            meeting_repo, evaluation_repo, user_query
        )

    @provide(scope=Scope.REQUEST)
    def get_my_submitted_evaluation_handler(
        self,
        meeting_repo: MeetingRepositoryPort,
        evaluation_repo: MeetingEvaluationRepositoryPort,
        user_query: UserQueryPort,
    ) -> GetMySubmittedEvaluationQueryHandler:
        return GetMySubmittedEvaluationQueryHandler(
            meeting_repo, evaluation_repo, user_query
        )

    @provide(scope=Scope.REQUEST)
    def on_meeting_created_notification_handler(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> OnMeetingCreatedNotificationHandler:
        return OnMeetingCreatedNotificationHandler(user_query, dispatcher)


__all__ = ["MeetingProvider"]
