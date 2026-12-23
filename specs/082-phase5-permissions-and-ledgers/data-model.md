# Mô hình Dữ liệu (Phase 1): PHA 5 — `permission_request`, `violation`, `bonus_point`

**Feature**: `082-phase5-permissions-and-ledgers` | **Date**: 2026-12-18

> Lưu ý: Không tạo Alembic migration mới ở Pha 5 — lược đồ đã hoàn tất sau Pha 1 (`052_permission_state_machine` và `053_violation_bonus_ledgers`).

---

## 1. Module `permission_request` (Tier 6 — `depends_on: ["user", "meeting", "homework"]`)

### Aggregate Root & Value Objects
- **`PermissionRequest(AggregateRoot[int])`** (`app/permission_request/domain/entity.py`):
  - `id: int | None`
  - `created_by: int` (user_id của người tạo đơn)
  - `category: PermissionCategory` (`ABSENCE`, `LATE`, `POSTPONE`, `CHANGE_MEETING`, `JOIN_MEETING`, `OTHER`)
  - `status: PermissionStatus` (`SUBMITTED`, `APPROVED`, `REJECTED`, `CANCELLED`)
  - `payload: PermissionPayload` (Pydantic Discriminated Union bất biến: `AbsencePayload`, `LatePayload`, `PostponePayload`, `ChangeMeetingPayload`, `JoinMeetingPayload`, `OtherPayload`)
  - `note: str`
  - `decided_by: int | None`, `decided_at: datetime | None`, `decision_note: str | None`
  - `cancelled_by: int | None`, `cancelled_at: datetime | None`, `cancel_reason: str | None`
  - Hành vi miền (State Machine):
    - `submit(...)` $\rightarrow$ khởi tạo trạng thái `SUBMITTED`, ghi `PermissionRequestSubmittedEvent`.
    - `approve(decided_by, decision_note, now)` $\rightarrow$ chỉ hợp lệ từ `SUBMITTED`; chuyển sang `APPROVED`, ghi `PermissionRequestApprovedEvent`.
    - `reject(decided_by, decision_note, now)` $\rightarrow$ chỉ hợp lệ từ `SUBMITTED`; chuyển sang `REJECTED`, ghi `PermissionRequestRejectedEvent`.
    - `cancel(cancelled_by, cancel_reason, now)` $\rightarrow$ chỉ hợp lệ từ `SUBMITTED` hoặc `APPROVED`; chuyển sang `CANCELLED`, ghi `PermissionRequestCancelledEvent`.

### ORM Model (Isolated)
- **`PermissionRequestModel`** (`permission_requests`): Kế thừa `SQLAlchemyAuditTimestampMixin` (**KHÔNG** dùng `is_deleted`), cột `payload` dùng `PermissionPayloadJSON(TypeDecorator)`, map đầy đủ `status`, `decided_by`, `decided_at`, `decision_note`, `cancelled_by`, `cancelled_at`, `cancel_reason`. Không import ORM module khác.

---

## 2. Module `violation` (Tier 7 — `depends_on: ["user", "meeting", "homework", "duty", "permission_request"]`)

### Aggregate Root & Value Objects
- **`ViolationLedgerEntry(AggregateRoot[int])`** (`app/violation/domain/entity.py`):
  - `id: int | None`
  - `user_id: int`
  - `entry_type: ViolationEntryType` (`CHARGE` | `WAIVER`)
  - `weight_delta: int` (`+1` cho `CHARGE`, `-1` cho `WAIVER`)
  - `reference_entry_id: int | None` (`None` cho `CHARGE`, trỏ tới `CHARGE.id` cho `WAIVER`)
  - `source_type: ViolationSourceType` (`MANUAL`, `MEETING_ABSENCE`, `MEETING_LATE`, `MEETING_EVAL_OVERDUE`, `HOMEWORK_OVERDUE`, `DUTY_OVERDUE`, `ADMIN_WAIVER`, `LEGACY_IMPORT`, `LEGACY_WAIVER`)
  - `source_id: str | None` (khóa lũy đẳng nguồn, ví dụ `"meeting:12:user:5"`)
  - `reason: str`
  - `occurred_at: datetime` (UTC, map cột `date`)
  - Factory methods:
    - `create_charge(...)` $\rightarrow$ `weight_delta = 1`, `reference_entry_id = None`, ghi `ViolationChargedEvent`.
    - `create_waiver(original_entry, reason, actor_id, occurred_at)` $\rightarrow$ kiểm tra `original_entry.entry_type == CHARGE`, đặt `weight_delta = -1`, `reference_entry_id = original_entry.id`, ghi `ViolationWaivedEvent`.

### ORM Model (Isolated)
- **`ViolationModel`** (`violations`): Kế thừa `SQLAlchemyAuditTimestampMixin` (**KHÔNG** có `is_deleted`), map `entry_type`, `weight_delta`, `reference_entry_id`, `source_type`, `source_id`, `date` (`DateTime(timezone=True)`). Không import `UserModel`.

---

## 3. Module `bonus_point` (Tier 7 — `depends_on: ["user", "meeting", "homework", "duty"]`)

### Aggregate Root & Value Objects
- **`BonusLedgerEntry(AggregateRoot[int])`** (`app/bonus_point/domain/entity.py`):
  - `id: int | None`
  - `user_id: int`
  - `entry_type: BonusEntryType` (`AWARD` | `REVERSAL`)
  - `points: int` (`> 0` cho `AWARD`, `< 0` bằng `-original.points` cho `REVERSAL`)
  - `activity_type: str` (map cột `type`, không null)
  - `reference_entry_id: int | None` (`None` cho `AWARD`, trỏ tới `AWARD.id` cho `REVERSAL`)
  - `source_type: str` (`MANUAL`, `ACTIVITY_CALCULATION`, `ADMIN_REVERSAL`, `LEGACY_IMPORT`)
  - `source_id: str | None`
  - `reason: str`
  - `occurred_at: datetime` (UTC, map cột `date`)
  - Factory methods:
    - `create_award(...)` $\rightarrow$ kiểm tra `points > 0`, ghi `BonusPointAwardedEvent`.
    - `create_reversal(original_entry, reason, actor_id, occurred_at)` $\rightarrow$ kiểm tra `original_entry.entry_type == AWARD`, đặt `points = -original_entry.points`, `reference_entry_id = original_entry.id`, ghi `BonusPointReversedEvent`.

### ORM Model (Isolated)
- **`BonusPointModel`** (`bonus_points`): Kế thừa `SQLAlchemyAuditTimestampMixin` (**KHÔNG** có `is_deleted`), map `entry_type`, `points`, `type`, `reference_entry_id`, `source_type`, `source_id`, `date` (`DateTime(timezone=True)`). Không import `UserModel`.
