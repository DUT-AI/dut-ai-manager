from app.permission_request.application.strategies.registry import (
    PermissionStrategyRegistry,
)
from app.permission_request.infrastructure.repository import PermissionRequestRepository


class DeletePermissionRequestUseCase:
    """Soft-delete a permission request after executing strategy rollback/recompute."""

    def __init__(
        self,
        repo: PermissionRequestRepository,
        strategy_registry: PermissionStrategyRegistry,
    ):
        self.repo = repo
        self.strategy_registry = strategy_registry

    def execute(self, request_id: int) -> bool:
        entity = self.repo.get_by_id(request_id)
        if not entity:
            return False

        if entity.created_by:
            strategy = self.strategy_registry.get(entity.category)
            strategy.on_deleted(entity, entity.created_by)

        return self.repo.delete(request_id)
