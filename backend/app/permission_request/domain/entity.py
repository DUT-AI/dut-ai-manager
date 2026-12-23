"""PermissionRequest aggregate root with an explicit state machine."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import Field, model_validator

from app.permission_request.contracts import (
    PermissionRequestApprovedEvent,
    PermissionRequestCancelledEvent,
    PermissionRequestRejectedEvent,
    PermissionRequestSubmittedEvent,
)
from app.permission_request.domain.payloads import (
    AbsencePayload,
    ChangeMeetingPayload,
    JoinMeetingPayload,
    LatePayload,
    PermissionPayloadUnion,
    PostponePayload,
)
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.events import DomainEvent
from app.shared.domain.exceptions import (
    InvalidStateTransitionError,
    ValidationDomainError,
)


class PermissionRequest(AggregateRoot[int]):
    """Aggregate root owning request status transitions and payload snapshots."""

    created_by: int = Field(gt=0)
    category: PermissionCategory
    status: PermissionStatus = PermissionStatus.SUBMITTED
    payload: PermissionPayloadUnion
    note: str = Field(min_length=1, max_length=500)
    decided_by: int | None = None
    decided_at: datetime | None = None
    decision_note: str | None = None
    cancelled_by: int | None = None
    cancelled_at: datetime | None = None
    cancel_reason: str | None = None
    updated_by: int | None = None

    @model_validator(mode="after")
    def _validate_payload_category(self) -> PermissionRequest:
        if self.payload.category != self.category:
            raise ValidationDomainError(
                "Payload category phải khớp với category của đơn",
                details={
                    "category": self.category.value,
                    "payload_category": self.payload.category.value,
                },
            )
        return self

    @property
    def user_id(self) -> int:
        return self.created_by

    @property
    def meeting_id(self) -> int | None:
        match self.payload:
            case (
                AbsencePayload(meeting_id=mid)
                | LatePayload(meeting_id=mid)
                | ChangeMeetingPayload(meeting_id=mid)
                | JoinMeetingPayload(meeting_id=mid)
            ):
                return mid
            case _:
                return None

    @property
    def old_meeting_id(self) -> int | None:
        match self.payload:
            case ChangeMeetingPayload(old_meeting_id=old_mid):
                return old_mid
            case _:
                return None

    @property
    def homework_id(self) -> int | None:
        match self.payload:
            case PostponePayload(homework_id=hid):
                return hid
            case _:
                return None

    @property
    def start_time(self) -> datetime | None:
        match self.payload:
            case LatePayload(start_time=st) | PostponePayload(start_time=st):
                return st
            case _:
                return None

    def assign_id(self, request_id: int) -> None:
        """Bind a persisted id and patch pending event ids."""
        self.id = request_id
        patched: list[DomainEvent] = []
        for event in self._pending_events:
            if isinstance(event, PermissionRequestSubmittedEvent):
                patched.append(
                    PermissionRequestSubmittedEvent(
                        request_id=request_id,
                        user_id=event.user_id,
                        category=event.category,
                        note=event.note,
                        start_time=event.start_time,
                    )
                )
            elif isinstance(event, PermissionRequestApprovedEvent):
                patched.append(
                    PermissionRequestApprovedEvent(
                        request_id=request_id,
                        user_id=event.user_id,
                        category=event.category,
                        meeting_id=event.meeting_id,
                        old_meeting_id=event.old_meeting_id,
                        homework_id=event.homework_id,
                        start_time=event.start_time,
                        decided_by=event.decided_by,
                        note=event.note,
                    )
                )
            elif isinstance(event, PermissionRequestRejectedEvent):
                patched.append(
                    PermissionRequestRejectedEvent(
                        request_id=request_id,
                        user_id=event.user_id,
                        category=event.category,
                        decided_by=event.decided_by,
                        decision_note=event.decision_note,
                    )
                )
            elif isinstance(event, PermissionRequestCancelledEvent):
                patched.append(
                    PermissionRequestCancelledEvent(
                        request_id=request_id,
                        user_id=event.user_id,
                        category=event.category,
                        cancelled_by=event.cancelled_by,
                        cancel_reason=event.cancel_reason,
                    )
                )
            else:
                patched.append(event)
        self._pending_events = patched

    @classmethod
    def submit(
        cls,
        *,
        created_by: int,
        category: PermissionCategory,
        payload: PermissionPayloadUnion,
        note: str,
        now: datetime | None = None,
        request_id: int | None = None,
    ) -> PermissionRequest:
        """Create a SUBMITTED request and record ``PermissionRequestSubmittedEvent``."""
        cleaned_note = note.strip()
        if not cleaned_note:
            raise ValidationDomainError("Vui lòng nhập lý do cho đơn xin phép")

        request = cls(
            id=request_id,
            created_by=created_by,
            category=category,
            status=PermissionStatus.SUBMITTED,
            payload=payload,
            note=cleaned_note,
            created_at=ensure_utc(now) if now is not None else datetime.now(UTC),
            updated_at=ensure_utc(now) if now is not None else datetime.now(UTC),
        )
        request.record_event(
            PermissionRequestSubmittedEvent(
                request_id=request_id or 0,
                user_id=created_by,
                category=category.value,
                note=cleaned_note,
                start_time=request.start_time,
            )
        )
        return request

    def approve(
        self,
        *,
        decided_by: int,
        decision_note: str | None,
        now: datetime,
    ) -> None:
        """Transition SUBMITTED -> APPROVED."""
        if self.status != PermissionStatus.SUBMITTED:
            raise InvalidStateTransitionError(
                "Chỉ có thể duyệt đơn đang ở trạng thái SUBMITTED",
                details={"request_id": self.id or 0, "status": self.status.value},
            )
        cleaned_note = (
            decision_note.strip()
            if decision_note is not None and decision_note.strip()
            else None
        )
        self.status = PermissionStatus.APPROVED
        self.decided_by = decided_by
        self.decided_at = ensure_utc(now)
        self.decision_note = cleaned_note
        self.updated_by = decided_by
        self.bump_version()
        self.record_event(
            PermissionRequestApprovedEvent(
                request_id=self.id or 0,
                user_id=self.created_by,
                category=self.category.value,
                meeting_id=self.meeting_id,
                old_meeting_id=self.old_meeting_id,
                homework_id=self.homework_id,
                start_time=self.start_time,
                decided_by=decided_by,
                note=self.note,
            )
        )

    def reject(
        self,
        *,
        decided_by: int,
        decision_note: str,
        now: datetime,
    ) -> None:
        """Transition SUBMITTED -> REJECTED."""
        if self.status != PermissionStatus.SUBMITTED:
            raise InvalidStateTransitionError(
                "Chỉ có thể từ chối đơn đang ở trạng thái SUBMITTED",
                details={"request_id": self.id or 0, "status": self.status.value},
            )
        cleaned_note = decision_note.strip()
        if not cleaned_note:
            raise ValidationDomainError("Vui lòng nhập lý do từ chối đơn")
        self.status = PermissionStatus.REJECTED
        self.decided_by = decided_by
        self.decided_at = ensure_utc(now)
        self.decision_note = cleaned_note
        self.updated_by = decided_by
        self.bump_version()
        self.record_event(
            PermissionRequestRejectedEvent(
                request_id=self.id or 0,
                user_id=self.created_by,
                category=self.category.value,
                decided_by=decided_by,
                decision_note=cleaned_note,
            )
        )

    def cancel(
        self,
        *,
        cancelled_by: int,
        cancel_reason: str,
        now: datetime,
    ) -> None:
        """Transition SUBMITTED/APPROVED -> CANCELLED."""
        if self.status not in (
            PermissionStatus.SUBMITTED,
            PermissionStatus.APPROVED,
        ):
            raise InvalidStateTransitionError(
                "Chỉ có thể hủy đơn ở trạng thái SUBMITTED hoặc APPROVED",
                details={"request_id": self.id or 0, "status": self.status.value},
            )
        cleaned_reason = cancel_reason.strip()
        if not cleaned_reason:
            raise ValidationDomainError("Vui lòng nhập lý do hủy đơn")
        self.status = PermissionStatus.CANCELLED
        self.cancelled_by = cancelled_by
        self.cancelled_at = ensure_utc(now)
        self.cancel_reason = cleaned_reason
        self.updated_by = cancelled_by
        self.bump_version()
        self.record_event(
            PermissionRequestCancelledEvent(
                request_id=self.id or 0,
                user_id=self.created_by,
                category=self.category.value,
                cancelled_by=cancelled_by,
                cancel_reason=cleaned_reason,
            )
        )


__all__ = ["PermissionRequest"]
