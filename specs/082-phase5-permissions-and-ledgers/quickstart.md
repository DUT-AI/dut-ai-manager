# Hướng dẫn Kiểm định Nhanh (Quickstart): PHA 5 (`permission_request`, `violation`, `bonus_point`)

**Feature**: `082-phase5-permissions-and-ledgers` | **Date**: 2026-12-18

## 1. Kiểm định Hàng rào Kiến trúc & Hiến pháp v1.15.0 (Exit Gate 1)
Chạy từ thư mục `backend/`:
```bash
# Kiểm tra biên giới module (0 import chéo ngoài contracts.py cho tất cả 10 module đã di cư)
.venv/bin/pytest tests/architecture/ tests/unit/architecture/ -v

# Kiểm tra lint & kiểu tĩnh
.venv/bin/ruff check app/core app/shared app/worker app/main.py app/user app/rbac app/team app/auth app/meeting app/homework app/duty app/permission_request app/violation app/bonus_point tests/integration/phase5
.venv/bin/ty check app/core/deps.py app/shared/providers.py app/user app/rbac app/team app/auth app/meeting app/homework app/duty app/permission_request app/violation app/bonus_point app/worker

# Kiểm tra tuyệt đối 0 # noqa, hasattr, getattr, type: ignore trong Pha 5
grep -rnE "(# noqa|hasattr\(|getattr\(|type: ignore)" app/permission_request app/violation app/bonus_point || echo "CLEAN"
```

## 2. Kiểm định Tích hợp trên PostgreSQL thật (Exit Gate 2)
```bash
cd backend
POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/integration/phase5/ -v
```
Các kịch bản bắt buộc phải xanh 100% (`0 skipped`):
1. **PermissionRequest State Machine & Facades**:
   - `JOIN_MEETING` tự động duyệt $\rightarrow$ ghi danh thành công qua `MeetingEnrollmentPort`; khi hết chỗ $\rightarrow$ rollback sạch.
   - `CHANGE_MEETING` tự động duyệt $\rightarrow$ chuyển ghế qua `MeetingEnrollmentPort`; `cancel` $\rightarrow$ hoàn tác về buổi cũ.
   - `POSTPONE` tự động duyệt $\rightarrow$ gia hạn bài tập qua `HomeworkDeadlinePort`; `cancel` $\rightarrow$ khôi phục hạn cũ.
   - `OTHER` $\rightarrow$ giữ ở `SUBMITTED`, Admin `approve`/`reject`, từ chối chuyển đổi không hợp lệ (`InvalidStateTransitionError`).
2. **Violation Immutable Ledger + Worker Outbox + `monthly_stats`**:
   - Worker nhận `HomeworkOverdueDetectedEvent` 2 lần (retry) $\rightarrow$ chỉ tạo duy nhất 1 `CHARGE (+1)`, `monthly_stats.violation_count == 1`.
   - Admin gọi `waive` $\rightarrow$ sinh `WAIVER (-1)` trỏ về `CHARGE.id`, `active_violation_count == 0`, `monthly_stats.violation_count == 0`; gọi `waive` lần 2 $\rightarrow$ bị từ chối `ResourceConflictError` (409).
3. **BonusPoint Immutable Ledger + `monthly_stats`**:
   - Admin gọi `award (+5)` $\rightarrow$ `net_points == 5`, `monthly_stats.bonus_points == 5`.
   - Admin gọi `reverse` $\rightarrow$ sinh `REVERSAL (-5)`, `net_points == 0`, `monthly_stats.bonus_points == 0`; gọi `reverse` lần 2 $\rightarrow$ `ResourceConflictError` (409).
