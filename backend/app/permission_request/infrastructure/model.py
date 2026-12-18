"""Isolated ORM model for ``permission_requests`` (schema head 052)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import TypeAdapter
from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, TypeDecorator

from app.permission_request.domain.entity import (
    PermissionRequest as PermissionRequestEntity,
)
from app.permission_request.domain.payloads import (
    BasePermissionPayload,
    PermissionPayloadUnion,
)
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import ValidationDomainError
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
)


class PermissionPayloadJSON(TypeDecorator[PermissionPayloadUnion]):
    """TypeDecorator serializing/deserializing the discriminated payload union."""

    impl = JSON
    cache_ok = True

    _adapter = TypeAdapter(PermissionPayloadUnion)

    def process_bind_param(
        self, value: object, dialect: Dialect
    ) -> dict[str, object] | None:
        if value is None:
            return None
        if isinstance(value, BasePermissionPayload):
            return value.model_dump(mode="json")
        if isinstance(value, dict):
            parsed = self._adapter.validate_python(value)
            return self._adapter.dump_python(parsed, mode="json")
        raise ValidationDomainError("Payload không hợp lệ cho đơn xin phép")

    def process_result_value(
        self, value: object, dialect: Dialect
    ) -> PermissionPayloadUnion | None:
        if value is None:
            return None
        if isinstance(value, dict):
            return self._adapter.validate_python(value)
        if isinstance(value, BasePermissionPayload):
            return self._adapter.validate_python(value.model_dump(mode="json"))
        raise ValidationDomainError("Payload lưu trong DB không hợp lệ")


class PermissionRequestModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``permission_requests`` without soft-delete."""

    __tablename__ = "permission_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    note: Mapped[str] = mapped_column(String(500))
    payload: Mapped[PermissionPayloadUnion] = mapped_column(
        PermissionPayloadJSON, nullable=False
    )
    status: Mapped[str] = mapped_column(String(30))
    decided_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decision_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cancelled_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancel_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    def to_entity(self) -> PermissionRequestEntity:
        if self.created_by is None:
            raise ValidationDomainError(
                "Đơn xin phép thiếu created_by",
                details={"request_id": self.id},
            )
        if self.payload is None:
            raise ValidationDomainError(
                "Đơn xin phép thiếu payload",
                details={"request_id": self.id},
            )
        return PermissionRequestEntity(
            id=self.id,
            created_by=self.created_by,
            category=PermissionCategory(self.category),
            status=PermissionStatus(self.status),
            payload=self.payload,
            note=self.note,
            decided_by=self.decided_by,
            decided_at=ensure_utc(self.decided_at)
            if self.decided_at is not None
            else None,
            decision_note=self.decision_note,
            cancelled_by=self.cancelled_by,
            cancelled_at=ensure_utc(self.cancelled_at)
            if self.cancelled_at is not None
            else None,
            cancel_reason=self.cancel_reason,
            updated_by=self.updated_by,
            created_at=self.created_at or datetime.now(UTC),
            updated_at=self.updated_at or datetime.now(UTC),
        )

    @classmethod
    def from_entity(cls, entity: PermissionRequestEntity) -> PermissionRequestModel:
        return cls(
            id=entity.id,
            category=entity.category.value,
            note=entity.note,
            payload=entity.payload,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            status=entity.status.value,
            decided_by=entity.decided_by,
            decided_at=entity.decided_at,
            decision_note=entity.decision_note,
            cancelled_by=entity.cancelled_by,
            cancelled_at=entity.cancelled_at,
            cancel_reason=entity.cancel_reason,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


__all__ = ["PermissionPayloadJSON", "PermissionRequestModel"]
