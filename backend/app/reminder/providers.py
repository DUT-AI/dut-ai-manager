"""Dishka provider for the ``reminder`` module (Tier 9)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.duty.contracts import DutyQueryPort
from app.homework.contracts import HomeworkQueryPort
from app.meeting.contracts import MeetingQueryPort
from app.reminder.application.commands import (
    CleanExpiredNotificationsCommandHandler,
    DeleteAllReadNotificationsCommandHandler,
    DeleteNotificationCommandHandler,
    MarkAllNotificationsReadCommandHandler,
    MarkNotificationReadCommandHandler,
    RegisterPushSubscriptionCommandHandler,
    ScanAndSendRemindersCommandHandler,
    SendWebPushCommandHandler,
    UnregisterPushSubscriptionCommandHandler,
)
from app.reminder.application.ports import WebPushPort
from app.reminder.application.queries import (
    GetUnreadCountQueryHandler,
    ListMyNotificationsQueryHandler,
)
from app.reminder.application.reminder_dispatcher import ReminderDispatcher
from app.reminder.application.scanners import (
    DutyTaskScanner,
    HomeworkTaskScanner,
    MeetingEvaluationTaskScanner,
    UpcomingMeetingTaskScanner,
)
from app.reminder.contracts import NotificationDispatchPort
from app.reminder.domain.repository import (
    NotificationRepositoryPort,
    PushSubscriptionRepositoryPort,
)
from app.reminder.infrastructure.dispatch_port import SqlNotificationDispatchPort
from app.reminder.infrastructure.repository import (
    AsyncNotificationRepository,
    AsyncPushSubscriptionRepository,
)
from app.reminder.infrastructure.web_push_service import WebPushService
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.user.contracts import UserQueryPort


class ReminderProvider(Provider):
    """Wires reminder repositories, dispatch port, scanners and handlers."""

    @provide(scope=Scope.REQUEST)
    def notification_repository(
        self, session: AsyncSession
    ) -> AsyncNotificationRepository:
        return AsyncNotificationRepository(session)

    @provide(scope=Scope.REQUEST)
    def notification_repository_port(
        self, repository: AsyncNotificationRepository
    ) -> NotificationRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def push_subscription_repository(
        self, session: AsyncSession
    ) -> AsyncPushSubscriptionRepository:
        return AsyncPushSubscriptionRepository(session)

    @provide(scope=Scope.REQUEST)
    def push_subscription_repository_port(
        self, repository: AsyncPushSubscriptionRepository
    ) -> PushSubscriptionRepositoryPort:
        return repository

    @provide(scope=Scope.APP)
    def web_push_service(self) -> WebPushService:
        return WebPushService(settings)

    @provide(scope=Scope.REQUEST)
    def web_push_port(self, service: WebPushService) -> WebPushPort:
        return service

    @provide(scope=Scope.REQUEST)
    def notification_dispatch_adapter(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> SqlNotificationDispatchPort:
        return SqlNotificationDispatchPort(user_query, dispatcher)

    @provide(scope=Scope.REQUEST)
    def notification_dispatch_port(
        self, adapter: SqlNotificationDispatchPort
    ) -> NotificationDispatchPort:
        return adapter

    @provide(scope=Scope.REQUEST)
    def reminder_dispatcher(
        self,
        dispatch_port: NotificationDispatchPort,
        user_query: UserQueryPort,
    ) -> ReminderDispatcher:
        return ReminderDispatcher(dispatch_port, user_query)

    @provide(scope=Scope.REQUEST)
    def homework_task_scanner(
        self,
        homework_query: HomeworkQueryPort,
        user_query: UserQueryPort,
    ) -> HomeworkTaskScanner:
        return HomeworkTaskScanner(homework_query, user_query)

    @provide(scope=Scope.REQUEST)
    def duty_task_scanner(
        self, duty_query: DutyQueryPort
    ) -> DutyTaskScanner:
        return DutyTaskScanner(duty_query)

    @provide(scope=Scope.REQUEST)
    def upcoming_meeting_task_scanner(
        self,
        meeting_query: MeetingQueryPort,
        user_query: UserQueryPort,
    ) -> UpcomingMeetingTaskScanner:
        return UpcomingMeetingTaskScanner(meeting_query, user_query)

    @provide(scope=Scope.REQUEST)
    def meeting_evaluation_task_scanner(
        self,
        meeting_query: MeetingQueryPort,
        user_query: UserQueryPort,
    ) -> MeetingEvaluationTaskScanner:
        return MeetingEvaluationTaskScanner(meeting_query, user_query)

    @provide(scope=Scope.REQUEST)
    def scan_and_send_reminders_handler(
        self,
        homework_scanner: HomeworkTaskScanner,
        duty_scanner: DutyTaskScanner,
        meeting_evaluation_scanner: MeetingEvaluationTaskScanner,
        upcoming_meeting_scanner: UpcomingMeetingTaskScanner,
        dispatcher: ReminderDispatcher,
        notification_repo: NotificationRepositoryPort,
    ) -> ScanAndSendRemindersCommandHandler:
        return ScanAndSendRemindersCommandHandler(
            [
                homework_scanner,
                duty_scanner,
                meeting_evaluation_scanner,
                upcoming_meeting_scanner,
            ],
            dispatcher,
            notification_repo,
        )

    @provide(scope=Scope.REQUEST)
    def mark_notification_read_handler(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> MarkNotificationReadCommandHandler:
        return MarkNotificationReadCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def mark_all_notifications_read_handler(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> MarkAllNotificationsReadCommandHandler:
        return MarkAllNotificationsReadCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def delete_notification_handler(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> DeleteNotificationCommandHandler:
        return DeleteNotificationCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def delete_all_read_notifications_handler(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> DeleteAllReadNotificationsCommandHandler:
        return DeleteAllReadNotificationsCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def clean_expired_notifications_handler(
        self,
        repository: NotificationRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> CleanExpiredNotificationsCommandHandler:
        return CleanExpiredNotificationsCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def register_push_subscription_handler(
        self,
        repository: PushSubscriptionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> RegisterPushSubscriptionCommandHandler:
        return RegisterPushSubscriptionCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def unregister_push_subscription_handler(
        self,
        repository: PushSubscriptionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> UnregisterPushSubscriptionCommandHandler:
        return UnregisterPushSubscriptionCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def send_web_push_handler(
        self,
        repository: PushSubscriptionRepositoryPort,
        uow: AsyncUnitOfWork,
        web_push: WebPushPort,
    ) -> SendWebPushCommandHandler:
        return SendWebPushCommandHandler(repository, uow, web_push)

    @provide(scope=Scope.REQUEST)
    def list_my_notifications_handler(
        self, repository: NotificationRepositoryPort
    ) -> ListMyNotificationsQueryHandler:
        return ListMyNotificationsQueryHandler(repository)

    @provide(scope=Scope.REQUEST)
    def get_unread_count_handler(
        self, repository: NotificationRepositoryPort
    ) -> GetUnreadCountQueryHandler:
        return GetUnreadCountQueryHandler(repository)


__all__ = ["ReminderProvider"]
