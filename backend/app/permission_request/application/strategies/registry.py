"""Registry mapping ``PermissionCategory`` to its strategy instance."""

from __future__ import annotations

from collections.abc import Sequence

from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.exceptions import ValidationDomainError


class PermissionStrategyRegistry:
    """Hold one strategy per category and resolve by category."""

    def __init__(self, strategies: Sequence[PermissionStrategy]) -> None:
        self._strategies: dict[PermissionCategory, PermissionStrategy] = {}
        for strategy in strategies:
            self._strategies[strategy.category] = strategy

    def get(self, category: PermissionCategory) -> PermissionStrategy:
        strategy = self._strategies.get(category)
        if strategy is None:
            raise ValidationDomainError(
                f"Không có chiến lược cho loại đơn {category.value}",
                details={"category": category.value},
            )
        return strategy


__all__ = ["PermissionStrategyRegistry"]
