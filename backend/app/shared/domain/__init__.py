"""Shared kernel domain primitives (Phase 2 — framework free)."""

from app.shared.domain.base_entity import BaseEntity
from app.shared.domain.events import DomainEvent, IntegrationEvent

__all__ = ["BaseEntity", "DomainEvent", "IntegrationEvent"]
