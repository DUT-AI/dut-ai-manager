# Nghiên cứu Kỹ thuật (Phase 0): PHA 5 — `permission_request`, `violation`, `bonus_point`

**Feature**: `082-phase5-permissions-and-ledgers` | **Date**: 2026-12-18

## 1. Máy trạng thái & Chiến lược Đơn xin phép (`permission_request`) không giữ 7 Repo ngoại lai

- **Decision**:
  - `PermissionRequest(AggregateRoot[int])` áp dụng máy trạng thái tường minh khớp với migration `052_permission_state_machine` (`is_deleted` đã bị xóa):
    - `SUBMITTED` $\rightarrow$ `APPROVED` | `REJECTED` | `CANCELLED`
    - `APPROVED` $\rightarrow$ `CANCELLED`
    - `REJECTED` / `CANCELLED` là trạng thái kết thúc (mọi chuyển đổi tiếp theo ném `InvalidStateTransitionError`).
  - `ApprovalPolicy`:
    - `AutoApprovalPolicy` áp dụng cho `ABSENCE`, `LATE`, `POSTPONE`, `CHANGE_MEETING`, `JOIN_MEETING`.
    - `ManualApprovalPolicy` áp dụng cho `OTHER` (giữ ở `SUBMITTED` chờ Quản trị viên duyệt/từ chối).
  - Các Strategy (`AbsenceStrategy`, `LateStrategy`, `PostponeStrategy`, `ChangeMeetingStrategy`, `JoinMeetingStrategy`, `OtherStrategy`) **chỉ gọi duy nhất** qua các cổng công khai của Pha 4 trong cùng `AsyncUnitOfWork`:
    - `ABSENCE`: `MeetingEnrollmentPort.mark_excused_absence` / `revoke_excused_absence`
    - `LATE`: `MeetingEnrollmentPort.set_excused_late_arrival` / `clear_excused_late_arrival`
    - `CHANGE_MEETING`: `MeetingEnrollmentPort.transfer_trainee` / `revert_transfer`
    - `JOIN_MEETING`: `MeetingEnrollmentPort.enroll_trainee` / `cancel_trainee_enrollment`
    - `POSTPONE`: `HomeworkDeadlinePort.extend_assignee_deadline` / `restore_assignee_deadline`
    - `OTHER`: không có side-effect trên `meeting`/`homework`.
- **Rationale**: Xóa bỏ hoàn toàn việc `permission_request` từng giữ tới 7 repository của `meeting`, `homework`, `duty`, `user`, `violation` và vi phạm biên giới module.

## 2. Đồng bộ Nguyên tử `monthly_stats` mà không vi phạm Ranh giới Module `user`

- **Decision**: Mở rộng `app/user/contracts.py` với `UserMonthlyStatsPort` (hiện thực hóa trong `app/user/infrastructure/monthly_stats_port.py` dùng chung `AsyncSession` trong `Scope.REQUEST` của `AsyncUnitOfWork`):
  - `adjust_violation_count(user_id: int, year: int, month: int, delta: int) -> None` (UPSERT nguyên tử vào `monthly_stats`, cập nhật `violation_count = GREATEST(0, violation_count + delta)`).
  - `adjust_bonus_points(user_id: int, year: int, month: int, delta: int) -> None` (UPSERT nguyên tử vào `monthly_stats`, cập nhật `bonus_points = bonus_points + delta`).
- **Rationale**: Cả `violation` và `bonus_point` đều ở Tier 7 (`depends_on` có `"user"`). Gọi qua `UserMonthlyStatsPort` giữ 0 import chéo vào `app/user/infrastructure/monthly_stats_model.py`, đồng thời đảm bảo bút toán sổ cái và `monthly_stats` commit/rollback cùng 1 giao dịch DB.

## 3. Sổ cái Bất biến (`violation` & `bonus_point`) và Chống Trùng lặp / Double-Waive

- **Decision**:
  - Cả 2 ORM models (`ViolationModel`, `BonusPointModel`) bỏ `SQLAlchemySoftDeleteMixin` / `is_deleted` (vì migration `053_violation_bonus_ledgers` đã drop `is_deleted`) và map đúng các cột sổ cái (`entry_type`, `weight_delta`, `reference_entry_id`, `source_type`, `source_id`).
  - Bảo vệ chống gỡ phạt/hoàn tác trùng lặp 2 lớp:
    1. Kiểm tra trong CommandHandler (`exists_waiver_for_charge` / `exists_reversal_for_award`) ném `ResourceConflictError`.
    2. Bắt `IntegrityError` từ partial unique index DB (`uq_violations_waiver_per_charge`, `uq_bonus_points_reversal_per_award`) dưới race-condition đồng thời và dịch sang `ResourceConflictError`.
  - Bảo vệ lũy đẳng cho Outbox Consumers của `violation`:
    - Trước khi tạo `CHARGE` tự động, kiểm tra cặp `(user_id, source_type, source_id)` đã tồn tại bút toán `CHARGE` chưa; nếu đã tồn tại thì bỏ qua an toàn (idempotent).
    - Kiểm tra `PermissionQueryPort` xem đã có đơn `APPROVED` hợp lệ cho buổi họp/bài tập đó chưa trước khi ghi phạt.
- **Rationale**: Bảo toàn 100% lịch sử kiểm toán, không bao giờ âm số dư hay lệch `monthly_stats` dù Worker retry hay 2 admin bấm gỡ phạt cùng lúc.

## 4. Outbox Worker Consumers cho Pha 5 (`app/worker/main.py`)

- **Decision**: Đăng ký các Outbox Consumers mới trên Worker:
  1. `meeting.unexcused_absence_detected.v1`, `meeting.unexcused_late_detected.v1`, `meeting.evaluation_overdue.v1`, `homework.overdue_detected.v1`, `duty.overdue_detected.v1` $\rightarrow$ `OnViolationSourceDetectedHandler` (lũy đẳng tạo `CHARGE` + cập nhật `monthly_stats` + ghi `ViolationChargedEvent`).
  2. `permission_request.approved.v1`, `permission_request.rejected.v1`, `permission_request.cancelled.v1` $\rightarrow$ `OnPermissionStatusNotificationHandler` (gửi thông báo qua `AsyncNotificationDispatcher` + `UserQueryPort`).
  3. `violation.charged.v1`, `violation.waived.v1` $\rightarrow$ `OnViolationNotificationHandler`.
  4. `bonus_point.awarded.v1`, `bonus_point.reversed.v1` $\rightarrow$ `OnBonusPointNotificationHandler`.
- **Rationale**: Xóa bỏ toàn bộ các `notification_handler.py` và `permission_handler.py` cũ dựa trên static `EventBus`.

## 5. Tuân thủ Hiến pháp v1.15.0 (Zero `# noqa`, Zero `hasattr`/`getattr`)

- **Decision**: Áp dụng nghiêm ngặt Nguyên tắc XIII, XVII, XIX, XX ngay từ lúc viết code Pha 5:
  - Không viết bất kỳ `# noqa` hoặc `# type: ignore` nào.
  - Mọi `payload` của `PermissionRequest` dùng Pydantic Discriminated Union (`ConfigDict(frozen=True)`) + SQLAlchemy `TypeDecorator` (`PermissionPayloadJSON`).
  - Mọi nhánh bắt lỗi I/O dùng lớp ngoại lệ cụ thể (`IntegrityError`, `ValueError`, `OSError`...).
