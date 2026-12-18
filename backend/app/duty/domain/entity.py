"""Cleaning duty aggregate root — pure Pydantic domain, no framework imports."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, time
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.duty.contracts import (
    DutyEvidenceSubmittedEvent,
    DutyOverdueDetectedEvent,
    DutyScheduledEvent,
)
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.events import DomainEvent
from app.shared.domain.exceptions import (
    InvalidStateTransitionError,
    ValidationDomainError,
)


class DutyStatus(StrEnum):
    PENDING = "PENDING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    VIOLATED = "VIOLATED"
    CANCELLED = "CANCELLED"


class DutyChecklistItem(BaseModel):
    """Immutable checklist item Value Object."""

    model_config = ConfigDict(frozen=True)

    id: str
    title: str
    checked: bool = False
    completed: bool = False
    assignee_id: int | None = None
    status: str | None = None


DEFAULT_DUTY_CHECKLIST: tuple[DutyChecklistItem, ...] = (
    DutyChecklistItem(id="floor", title="Quét & lau sàn phòng", checked=True),
    DutyChecklistItem(id="tables", title="Lau bàn ghế học tập", checked=True),
    DutyChecklistItem(id="fans", title="Lau quạt bụi", checked=False),
    DutyChecklistItem(id="cabinets", title="Sắp xếp & lau tủ", checked=False),
    DutyChecklistItem(id="windows", title="Lau cửa kính & cửa ra vào", checked=False),
)


def default_duty_checklist() -> list[DutyChecklistItem]:
    """Return a fresh copy of the canonical 5-item checklist."""
    return list(DEFAULT_DUTY_CHECKLIST)


def duty_date_to_utc(duty_date: date, at_time: time | None = None) -> datetime:
    """Convert a duty date (plus optional start time) to a UTC datetime."""
    return datetime.combine(duty_date, at_time or time.min).replace(tzinfo=UTC)


class CleaningDuty(AggregateRoot[int]):
    """Cleaning duty aggregate owning schedule, workflow and evidence state."""

    duty_date: date
    start_time: time | None = None
    end_time: time | None = None
    team_ids: list[int] = Field(default_factory=list)
    meeting_id: int | None = None
    status: DutyStatus = DutyStatus.PENDING
    responsible_ids: list[int] = Field(default_factory=list)
    random_round: int = 1
    checklist: list[DutyChecklistItem] = Field(default_factory=default_duty_checklist)
    note: str | None = None
    evidence_image_urls: list[str] = Field(default_factory=list)
    submitted_by: int | None = None
    submitted_at: datetime | None = None
    approved_by: int | None = None
    approved_at: datetime | None = None
    rejected_by: int | None = None
    rejected_at: datetime | None = None
    rejection_reason: str | None = None
    created_by: int | None = None
    updated_by: int | None = None

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def normalize_team_ids(raw: int | Sequence[int] | None) -> list[int]:
        """Normalize a single/legacy team id or sequence into a deduped list."""
        return CleaningDuty._normalize_ids(raw, label="team_id")

    @staticmethod
    def normalize_user_ids(raw: int | Sequence[int] | None) -> list[int]:
        """Normalize responsible/assignee ids into a deduped list."""
        return CleaningDuty._normalize_ids(raw, label="user_id")

    @staticmethod
    def _normalize_ids(raw: int | Sequence[int] | None, *, label: str) -> list[int]:
        if raw is None:
            return []
        values: Sequence[int] = [raw] if isinstance(raw, int) else raw
        result: list[int] = []
        seen: set[int] = set()
        for value in values:
            identifier = int(value)
            if identifier <= 0:
                raise ValidationDomainError(
                    "Mã tham chiếu phải là số dương",
                    details={label: str(value)},
                )
            if identifier not in seen:
                seen.add(identifier)
                result.append(identifier)
        return result

    @staticmethod
    def normalize_checklist(
        items: Sequence[DutyChecklistItem] | None,
    ) -> list[DutyChecklistItem]:
        if items is None:
            return default_duty_checklist()
        return list(items)

    @staticmethod
    def checklist_has_task(items: Sequence[DutyChecklistItem]) -> bool:
        return any(item.checked or item.completed for item in items)

    # ----------------------------------------------------------------- factories
    @classmethod
    def schedule(
        cls,
        *,
        duty_date: date,
        team_ids: int | Sequence[int] | None = None,
        start_time: time | None = None,
        end_time: time | None = None,
        meeting_id: int | None = None,
        responsible_ids: int | Sequence[int] | None = None,
        random_round: int = 1,
        checklist: Sequence[DutyChecklistItem] | None = None,
        note: str | None = None,
        duty_id: int | None = None,
    ) -> CleaningDuty:
        """Create a new pending duty schedule and record ``DutyScheduledEvent``."""
        normalized_team_ids = cls.normalize_team_ids(team_ids)
        normalized_responsible_ids = cls.normalize_user_ids(responsible_ids)
        duty = cls(
            id=duty_id,
            duty_date=duty_date,
            start_time=start_time,
            end_time=end_time,
            team_ids=normalized_team_ids,
            meeting_id=meeting_id,
            status=DutyStatus.PENDING,
            responsible_ids=normalized_responsible_ids,
            random_round=random_round or 1,
            checklist=cls.normalize_checklist(checklist),
            note=note,
        )
        duty.record_event(
            DutyScheduledEvent(
                duty_id=duty_id or 0,
                meeting_id=meeting_id,
                responsible_user_ids=tuple(normalized_responsible_ids),
                duty_date=duty_date_to_utc(duty_date, start_time),
            )
        )
        return duty

    def assign_id(self, duty_id: int) -> None:
        """Bind a persisted id and patch pending event ids."""
        self.id = duty_id
        patched: list[DomainEvent] = []
        for event in self._pending_events:
            if isinstance(event, DutyScheduledEvent):
                patched.append(
                    DutyScheduledEvent(
                        duty_id=duty_id,
                        meeting_id=event.meeting_id,
                        responsible_user_ids=event.responsible_user_ids,
                        duty_date=event.duty_date,
                    )
                )
            elif isinstance(event, DutyEvidenceSubmittedEvent):
                patched.append(
                    DutyEvidenceSubmittedEvent(
                        duty_id=duty_id, submitted_by=event.submitted_by
                    )
                )
            elif isinstance(event, DutyOverdueDetectedEvent):
                patched.append(
                    DutyOverdueDetectedEvent(
                        duty_id=duty_id,
                        user_ids=event.user_ids,
                        occurred_at=event.occurred_at,
                        reason=event.reason,
                    )
                )
            else:
                patched.append(event)
        self._pending_events = patched

    # ---------------------------------------------------------------- behaviours
    @property
    def has_at_least_one_task(self) -> bool:
        return self.checklist_has_task(self.checklist)

    @property
    def assigned_user_ids(self) -> list[int]:
        """Responsible ids when present, otherwise checklist assignees."""
        if self.responsible_ids:
            return list(self.responsible_ids)
        return list(
            dict.fromkeys(
                item.assignee_id
                for item in self.checklist
                if item.assignee_id is not None
            )
        )

    def apply_update(
        self,
        *,
        duty_date: date | None = None,
        start_time: time | None = None,
        end_time: time | None = None,
        team_ids: Sequence[int] | None = None,
        meeting_id: int | None = None,
        checklist: Sequence[DutyChecklistItem] | None = None,
        note: str | None = None,
        responsible_ids: Sequence[int] | None = None,
        random_round: int | None = None,
    ) -> None:
        """Apply optional admin edits to an existing duty."""
        if duty_date is not None:
            self.duty_date = duty_date
        if start_time is not None:
            self.start_time = start_time
        if end_time is not None:
            self.end_time = end_time
        if team_ids is not None:
            self.team_ids = self.normalize_team_ids(team_ids)
        if meeting_id is not None:
            self.meeting_id = meeting_id
        if checklist is not None:
            self.checklist = list(checklist)
        if note is not None:
            self.note = note
        if responsible_ids is not None:
            self.responsible_ids = self.normalize_user_ids(responsible_ids)
        if random_round is not None:
            self.random_round = random_round

    def reopen(
        self,
        *,
        start_time: time | None = None,
        end_time: time | None = None,
        meeting_id: int | None = None,
        checklist: Sequence[DutyChecklistItem] | None = None,
        note: str | None = None,
        responsible_ids: Sequence[int] | None = None,
        random_round: int | None = None,
    ) -> bool:
        """Re-enable a pending/cancelled duty; returns whether anything changed."""
        previous_status = self.status
        previous_start = self.start_time
        previous_end = self.end_time
        previous_meeting = self.meeting_id
        previous_checklist = list(self.checklist)
        previous_note = self.note
        previous_responsible = list(self.responsible_ids)
        previous_round = self.random_round

        self.status = DutyStatus.PENDING
        if start_time is not None:
            self.start_time = start_time
        if end_time is not None:
            self.end_time = end_time
        if meeting_id is not None:
            self.meeting_id = meeting_id
        if checklist is not None:
            self.checklist = list(checklist)
        if note is not None:
            self.note = note
        if responsible_ids is not None:
            self.responsible_ids = self.normalize_user_ids(responsible_ids)
        if random_round is not None:
            self.random_round = random_round

        changed = (
            previous_status != self.status
            or previous_start != self.start_time
            or previous_end != self.end_time
            or previous_meeting != self.meeting_id
            or previous_checklist != self.checklist
            or previous_note != self.note
            or previous_responsible != self.responsible_ids
            or previous_round != self.random_round
        )
        if changed:
            self.record_event(
                DutyScheduledEvent(
                    duty_id=self.id or 0,
                    meeting_id=self.meeting_id,
                    responsible_user_ids=tuple(self.responsible_ids),
                    duty_date=duty_date_to_utc(self.duty_date, self.start_time),
                )
            )
        return changed

    def apply_meeting_schedule(
        self,
        *,
        duty_date: date,
        start_time: time | None,
        end_time: time | None,
    ) -> bool:
        """Sync date/time from a meeting event; returns whether it changed."""
        if (
            self.duty_date == duty_date
            and self.start_time == start_time
            and self.end_time == end_time
        ):
            return False
        self.duty_date = duty_date
        self.start_time = start_time
        self.end_time = end_time
        return True

    def mark_cancelled(self) -> None:
        if self.status == DutyStatus.COMPLETED:
            raise InvalidStateTransitionError(
                "Ca trực nhật đã hoàn thành nghiệm thu (COMPLETED), không thể xóa."
            )
        if self.status == DutyStatus.AWAITING_APPROVAL:
            raise InvalidStateTransitionError(
                "Ca trực nhật đang chờ Admin/HR duyệt minh chứng "
                "(AWAITING APPROVAL), không thể xóa."
            )
        self.status = DutyStatus.CANCELLED

    def submit_evidence(
        self,
        *,
        submitted_by: int,
        evidence_urls: Sequence[str],
        checklist: Sequence[DutyChecklistItem],
        note: str | None,
        submitted_at: datetime,
    ) -> None:
        """Submit evidence and move status to AWAITING_APPROVAL."""
        if not evidence_urls:
            raise ValidationDomainError(
                "Vui lòng tải lên ít nhất 1 ảnh minh chứng thành phẩm"
            )
        normalized_checklist = list(checklist)
        if not self.checklist_has_task(normalized_checklist):
            raise ValidationDomainError(
                "Vui lòng tích chọn ít nhất 1 đầu việc trực nhật đã thực hiện"
            )

        self.checklist = normalized_checklist
        self.note = note.strip() if note and note.strip() else None

        combined = list(self.evidence_image_urls)
        for url in evidence_urls:
            if url not in combined:
                combined.append(url)
        self.evidence_image_urls = combined

        self.submitted_by = submitted_by
        self.submitted_at = submitted_at
        self.status = DutyStatus.AWAITING_APPROVAL
        self.rejection_reason = None
        self.record_event(
            DutyEvidenceSubmittedEvent(
                duty_id=self.id or 0, submitted_by=submitted_by
            )
        )

    def approve(
        self, actor_id: int, *, approved_at: datetime | None = None
    ) -> None:
        """Admin/HR approves the evidence and completes the duty."""
        if self.status != DutyStatus.AWAITING_APPROVAL:
            raise InvalidStateTransitionError(
                "Chỉ có thể duyệt ca trực đang ở trạng thái chờ duyệt"
            )
        self.status = DutyStatus.COMPLETED
        self.approved_by = actor_id
        self.approved_at = approved_at or datetime.now(UTC)
        self.rejection_reason = None

    def reject(
        self,
        actor_id: int,
        reason: str,
        *,
        rejected_at: datetime | None = None,
    ) -> None:
        """Admin/HR rejects submitted evidence with a reason."""
        if self.status != DutyStatus.AWAITING_APPROVAL:
            raise InvalidStateTransitionError(
                "Chỉ có thể từ chối ca trực đang ở trạng thái chờ duyệt"
            )
        cleaned_reason = (reason or "").strip()
        if not cleaned_reason:
            raise ValidationDomainError(
                "Vui lòng nhập lý do từ chối để học viên khắc phục"
            )
        self.status = DutyStatus.REJECTED
        self.rejected_by = actor_id
        self.rejected_at = rejected_at or datetime.now(UTC)
        self.rejection_reason = cleaned_reason

    def mark_overdue(
        self,
        occurred_at: datetime,
        reason: str,
        *,
        user_ids: Sequence[int] | None = None,
    ) -> None:
        """Mark an unfinished duty as violated and record an overdue event."""
        if self.status not in (DutyStatus.PENDING, DutyStatus.REJECTED):
            raise InvalidStateTransitionError(
                "Chỉ có thể đánh dấu quá hạn ca trực đang chờ hoặc bị từ chối"
            )
        target_ids = (
            list(user_ids)
            if user_ids is not None
            else self.assigned_user_ids
        )
        normalized_ids = tuple(self.normalize_user_ids(target_ids))
        self.status = DutyStatus.VIOLATED
        self.record_event(
            DutyOverdueDetectedEvent(
                duty_id=self.id or 0,
                user_ids=normalized_ids,
                occurred_at=occurred_at,
                reason=reason,
            )
        )


__all__ = [
    "CleaningDuty",
    "DEFAULT_DUTY_CHECKLIST",
    "DutyChecklistItem",
    "DutyStatus",
    "default_duty_checklist",
    "duty_date_to_utc",
]
