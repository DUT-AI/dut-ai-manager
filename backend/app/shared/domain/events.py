"""Pure domain/integration event base classes.

Kept dependency-free (Pydantic only) so module ``contracts.py`` files can define
immutable integration events without importing the in-process event bus or any
framework/infrastructure package.
"""

from pydantic import BaseModel, ConfigDict


class DomainEvent(BaseModel):
    """Base class for all domain events."""

    pass


class IntegrationEvent(DomainEvent):
    """Immutable event published across module boundaries (frozen by contract)."""

    model_config = ConfigDict(frozen=True)


__all__ = ["DomainEvent", "IntegrationEvent"]
