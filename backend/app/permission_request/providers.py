"""Dishka provider for the ``permission_request`` module (Tier 6)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.contracts import HomeworkDeadlinePort, HomeworkQueryPort
from app.meeting.contracts import MeetingEnrollmentPort, MeetingQueryPort
from app.permission_request.application.commands import (
    ApprovePermissionRequestCommandHandler,
    CancelPermissionRequestCommandHandler,
    RejectPermissionRequestCommandHandler,
    SubmitPermissionRequestCommandHandler,
)
from app.permission_request.application.event_handlers import (
    OnPermissionStatusNotificationHandler,
)
from app.permission_request.application.ports import (
    PermissionRequestReadPort,
    PermissionRequestRepositoryPort,
)
from app.permission_request.application.queries import (
    GetPermissionRequestDetailQueryHandler,
    ListPermissionRequestsQueryHandler,
)
from app.permission_request.application.strategies import (
    AbsenceStrategy,
    ChangeMeetingStrategy,
    JoinMeetingStrategy,
    LateStrategy,
    OtherStrategy,
    PermissionStrategyRegistry,
    PostponeStrategy,
)
from app.permission_request.contracts import PermissionQueryPort
from app.permission_request.infrastructure.query_port import SqlPermissionQueryPort
from app.permission_request.infrastructure.repository import (
    AsyncPermissionRequestRepository,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.user.contracts import UserQueryPort


class PermissionRequestProvider(Provider):
    """Wires permission_request repositories, ports, strategies and handlers."""

    @provide(scope=Scope.REQUEST)
    def permission_request_repository(
        self, session: AsyncSession
    ) -> AsyncPermissionRequestRepository:
        return AsyncPermissionRequestRepository(session)

    @provide(scope=Scope.REQUEST)
    def permission_request_repository_port(
        self, repository: AsyncPermissionRequestRepository
    ) -> PermissionRequestRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_permission_query_port(
        self, session: AsyncSession
    ) -> SqlPermissionQueryPort:
        return SqlPermissionQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def permission_query_port(
        self, port: SqlPermissionQueryPort
    ) -> PermissionQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def permission_request_read_port(
        self, port: SqlPermissionQueryPort
    ) -> PermissionRequestReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def permission_strategy_registry(
        self,
        repository_port: PermissionRequestRepositoryPort,
        meeting_query: MeetingQueryPort,
        meeting_enrollment: MeetingEnrollmentPort,
        homework_query: HomeworkQueryPort,
        homework_deadline: HomeworkDeadlinePort,
    ) -> PermissionStrategyRegistry:
        strategies = [
            AbsenceStrategy(repository_port, meeting_query, meeting_enrollment),
            LateStrategy(repository_port, meeting_query, meeting_enrollment),
            PostponeStrategy(homework_query, homework_deadline),
            ChangeMeetingStrategy(meeting_query, meeting_enrollment),
            JoinMeetingStrategy(meeting_query, meeting_enrollment),
            OtherStrategy(),
        ]
        return PermissionStrategyRegistry(strategies)

    @provide(scope=Scope.REQUEST)
    def submit_permission_request_handler(
        self,
        repository_port: PermissionRequestRepositoryPort,
        uow: AsyncUnitOfWork,
        registry: PermissionStrategyRegistry,
    ) -> SubmitPermissionRequestCommandHandler:
        return SubmitPermissionRequestCommandHandler(
            repository_port, uow, registry
        )

    @provide(scope=Scope.REQUEST)
    def approve_permission_request_handler(
        self,
        repository_port: PermissionRequestRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> ApprovePermissionRequestCommandHandler:
        return ApprovePermissionRequestCommandHandler(repository_port, uow)

    @provide(scope=Scope.REQUEST)
    def reject_permission_request_handler(
        self,
        repository_port: PermissionRequestRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> RejectPermissionRequestCommandHandler:
        return RejectPermissionRequestCommandHandler(repository_port, uow)

    @provide(scope=Scope.REQUEST)
    def cancel_permission_request_handler(
        self,
        repository_port: PermissionRequestRepositoryPort,
        uow: AsyncUnitOfWork,
        registry: PermissionStrategyRegistry,
    ) -> CancelPermissionRequestCommandHandler:
        return CancelPermissionRequestCommandHandler(
            repository_port, uow, registry
        )

    @provide(scope=Scope.REQUEST)
    def list_permission_requests_handler(
        self,
        read_port: PermissionRequestReadPort,
        user_query: UserQueryPort,
    ) -> ListPermissionRequestsQueryHandler:
        return ListPermissionRequestsQueryHandler(
            read_port, user_query=user_query
        )

    @provide(scope=Scope.REQUEST)
    def get_permission_request_detail_handler(
        self,
        read_port: PermissionRequestReadPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
        homework_query: HomeworkQueryPort,
    ) -> GetPermissionRequestDetailQueryHandler:
        return GetPermissionRequestDetailQueryHandler(
            read_port,
            user_query=user_query,
            meeting_query=meeting_query,
            homework_query=homework_query,
        )

    @provide(scope=Scope.REQUEST)
    def on_permission_status_notification_handler(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> OnPermissionStatusNotificationHandler:
        return OnPermissionStatusNotificationHandler(user_query, dispatcher)


__all__ = ["PermissionRequestProvider"]
