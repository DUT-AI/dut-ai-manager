from dishka import Provider, Scope, provide
from sqlalchemy.orm import Session

from app.permission_request.infrastructure.repository import PermissionRequestRepository
from app.shared.infrastructure.notification.dispatcher import (
    UnifiedNotificationDispatcher,
)
from app.user.infrastructure.repository import UserRepository
from app.violation.application import (
    BulkDeleteViolationsUseCase,
    CreateViolationUseCase,
    DeleteViolationUseCase,
    GetViolationsUseCase,
    RestoreViolationUseCase,
    UpdateViolationUseCase,
)
from app.violation.application.event_handlers import AutomatedViolationHandler
from app.violation.infrastructure.repository import ViolationRepository
from app.violation.notification_handler import ViolationNotificationHandler
from app.violation.permission_handler import PermissionViolationHandler


class ViolationModuleProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def get_violation_repo(self, session: Session) -> ViolationRepository:
        return ViolationRepository(session)

    @provide
    def create_violation_uc(self, repo: ViolationRepository) -> CreateViolationUseCase:
        return CreateViolationUseCase(repo)

    @provide
    def get_violations_uc(self, repo: ViolationRepository) -> GetViolationsUseCase:
        return GetViolationsUseCase(repo)

    @provide
    def update_violation_uc(self, repo: ViolationRepository) -> UpdateViolationUseCase:
        return UpdateViolationUseCase(repo)

    @provide
    def delete_violation_uc(self, repo: ViolationRepository) -> DeleteViolationUseCase:
        return DeleteViolationUseCase(repo)

    @provide
    def bulk_delete_violations_uc(
        self, repo: ViolationRepository
    ) -> BulkDeleteViolationsUseCase:
        return BulkDeleteViolationsUseCase(repo)

    @provide
    def restore_violation_uc(
        self, repo: ViolationRepository
    ) -> RestoreViolationUseCase:
        return RestoreViolationUseCase(repo)

    @provide
    def get_permission_handler(
        self,
        create_violation_uc: CreateViolationUseCase,
        permission_repo: PermissionRequestRepository,
    ) -> PermissionViolationHandler:
        return PermissionViolationHandler(create_violation_uc, permission_repo)

    @provide
    def get_automated_violation_handler(
        self,
        create_violation_uc: CreateViolationUseCase,
        permission_repo: PermissionRequestRepository,
        user_repo: UserRepository,
        violation_repo: ViolationRepository,
    ) -> AutomatedViolationHandler:
        return AutomatedViolationHandler(
            create_violation_uc, permission_repo, user_repo, violation_repo
        )

    @provide
    def get_violation_notification_handler(
        self,
        dispatcher: UnifiedNotificationDispatcher,
    ) -> ViolationNotificationHandler:
        return ViolationNotificationHandler(dispatcher)
