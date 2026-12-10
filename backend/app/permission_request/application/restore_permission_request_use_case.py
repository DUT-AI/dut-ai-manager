from app.permission_request.application.strategies.registry import (
    PermissionStrategyRegistry,
)
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.infrastructure.repository import PermissionRequestRepository


class RestorePermissionRequestUseCase:
    """Restore a soft-deleted permission request after re-validating its strategy rules."""

    def __init__(
        self,
        repo: PermissionRequestRepository,
        strategy_registry: PermissionStrategyRegistry,
    ):
        self.repo = repo
        self.strategy_registry = strategy_registry

    async def execute(self, request_id: int) -> PermissionRequest | None:
        entity = self.repo.get_by_id_including_deleted(request_id)
        if not entity or not entity.is_deleted:
            return None

        strategy = self.strategy_registry.get(entity.category)
        strategy.validate(entity)

        restored = self.repo.restore(entity)
        if restored.created_by:
            await strategy.on_created(restored, restored.created_by)
        return restored
