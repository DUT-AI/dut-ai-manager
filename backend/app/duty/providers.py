"""Dishka provider for the ``duty`` module (Tier 5)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.duty.application.commands import (
    ApproveDutyCommandHandler,
    CheckOverdueDutiesCommandHandler,
    CreateDutyCommandHandler,
    DeleteDutyCommandHandler,
    RejectDutyCommandHandler,
    RestoreDutyCommandHandler,
    SubmitDutyEvidenceCommandHandler,
    ToggleDutyScheduleCommandHandler,
    UpdateDutyCommandHandler,
)
from app.duty.application.event_handlers import (
    OnDutyScheduledNotificationHandler,
    OnMeetingScheduleUpdatedDutyHandler,
    OnTraineeEnrolledDutyHandler,
)
from app.duty.application.ports import (
    DutyReadPort,
    DutyRepositoryPort,
    EvidenceStoragePort,
    NotificationDedupPort,
)
from app.duty.application.queries import (
    GetActiveDutiesByMeetingQueryHandler,
    GetDutyByIdQueryHandler,
    GetMyDutiesQueryHandler,
    ListDutiesQueryHandler,
)
from app.duty.contracts import DutyQueryPort
from app.duty.infrastructure.query_port import SqlDutyQueryPort
from app.duty.infrastructure.repository import AsyncDutyRepository
from app.duty.infrastructure.storage import (
    MinioEvidenceStorageAdapter,
    SqlNotificationDedupAdapter,
)
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.minio_service import MinioService
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class DutyProvider(Provider):
    """Wires duty repositories, ports, storage and CQRS/event handlers."""

    @provide(scope=Scope.REQUEST)
    def duty_repository(self, session: AsyncSession) -> AsyncDutyRepository:
        return AsyncDutyRepository(session)

    @provide(scope=Scope.REQUEST)
    def duty_repository_port(
        self, repository: AsyncDutyRepository
    ) -> DutyRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def duty_read_port(self, session: AsyncSession) -> DutyReadPort:
        return AsyncDutyRepository(session)

    @provide(scope=Scope.REQUEST)
    def sql_duty_query_port(
        self, session: AsyncSession, team_query: TeamQueryPort
    ) -> SqlDutyQueryPort:
        return SqlDutyQueryPort(session, team_query)

    @provide(scope=Scope.REQUEST)
    def duty_query_port(self, port: SqlDutyQueryPort) -> DutyQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def evidence_storage(self, minio: MinioService) -> EvidenceStoragePort:
        return MinioEvidenceStorageAdapter(minio)

    @provide(scope=Scope.REQUEST)
    def notification_dedup(
        self, session: AsyncSession
    ) -> NotificationDedupPort:
        return SqlNotificationDedupAdapter(session)

    @provide(scope=Scope.REQUEST)
    def create_duty_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> CreateDutyCommandHandler:
        return CreateDutyCommandHandler(
            duty_repo, uow, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def update_duty_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> UpdateDutyCommandHandler:
        return UpdateDutyCommandHandler(
            duty_repo, uow, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def delete_duty_handler(
        self, duty_repo: DutyRepositoryPort, uow: AsyncUnitOfWork
    ) -> DeleteDutyCommandHandler:
        return DeleteDutyCommandHandler(duty_repo, uow)

    @provide(scope=Scope.REQUEST)
    def restore_duty_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> RestoreDutyCommandHandler:
        return RestoreDutyCommandHandler(
            duty_repo, uow, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def toggle_duty_schedule_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> ToggleDutyScheduleCommandHandler:
        return ToggleDutyScheduleCommandHandler(
            duty_repo, uow, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def submit_duty_evidence_handler(
        self,
        duty_repo: DutyRepositoryPort,
        storage: EvidenceStoragePort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> SubmitDutyEvidenceCommandHandler:
        return SubmitDutyEvidenceCommandHandler(
            duty_repo, storage, uow, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def approve_duty_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> ApproveDutyCommandHandler:
        return ApproveDutyCommandHandler(
            duty_repo, uow, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def reject_duty_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> RejectDutyCommandHandler:
        return RejectDutyCommandHandler(
            duty_repo, uow, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def check_overdue_duties_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> CheckOverdueDutiesCommandHandler:
        return CheckOverdueDutiesCommandHandler(
            duty_repo, uow, team_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def list_duties_handler(
        self,
        read_port: DutyReadPort,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> ListDutiesQueryHandler:
        return ListDutiesQueryHandler(
            read_port, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def get_duty_by_id_handler(
        self,
        read_port: DutyReadPort,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> GetDutyByIdQueryHandler:
        return GetDutyByIdQueryHandler(
            read_port, team_query, user_query, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def get_my_duties_handler(
        self, query_port: DutyQueryPort
    ) -> GetMyDutiesQueryHandler:
        return GetMyDutiesQueryHandler(query_port)

    @provide(scope=Scope.REQUEST)
    def get_active_duties_by_meeting_handler(
        self, query_port: DutyQueryPort
    ) -> GetActiveDutiesByMeetingQueryHandler:
        return GetActiveDutiesByMeetingQueryHandler(query_port)

    @provide(scope=Scope.REQUEST)
    def on_trainee_enrolled_duty_handler(
        self,
        duty_query: DutyQueryPort,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> OnTraineeEnrolledDutyHandler:
        return OnTraineeEnrolledDutyHandler(
            duty_query, user_query, dispatcher, dedup
        )

    @provide(scope=Scope.REQUEST)
    def on_meeting_schedule_updated_duty_handler(
        self,
        duty_repo: DutyRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> OnMeetingScheduleUpdatedDutyHandler:
        return OnMeetingScheduleUpdatedDutyHandler(
            duty_repo, uow, user_query, dispatcher, dedup
        )

    @provide(scope=Scope.REQUEST)
    def on_duty_scheduled_notification_handler(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
        dedup: NotificationDedupPort,
    ) -> OnDutyScheduledNotificationHandler:
        return OnDutyScheduledNotificationHandler(
            user_query, dispatcher, dedup
        )


__all__ = ["DutyProvider"]
