# Hướng dẫn Kiểm định Nhanh (Quickstart): PHA 4 (`meeting`, `homework`, `duty`)

**Feature**: `081-phase4-core-resources` | **Date**: 2026-12-16

## 1. Kiểm định Hàng rào Kiến trúc & Kiểm tra Tĩnh (Exit Gate 1)
Chạy từ thư mục `backend/`:
```bash
# Kiểm tra biên giới module (0 import chéo ngoài contracts.py cho user, rbac, team, auth, meeting, homework, duty)
.venv/bin/pytest tests/architecture/ tests/unit/architecture/ -v

# Kiểm tra lint (DTZ, ASYNC, UP)
.venv/bin/ruff check app/core app/shared app/worker app/main.py app/user app/rbac app/team app/auth app/meeting app/homework app/duty tests/integration/phase4

# Kiểm tra kiểu tĩnh
.venv/bin/ty check app/core/deps.py app/shared/providers.py app/user app/rbac app/team app/auth app/meeting app/homework app/duty app/worker
```

## 2. Kiểm định Tích hợp & Đồng thời trên PostgreSQL thật (Exit Gate 2)
```bash
cd backend
.venv/bin/pytest tests/integration/phase2/ tests/integration/phase3/ tests/integration/phase4/ -v
```
Các kịch bản bắt buộc phải xanh 100%:
1. **Meeting Self-Roster & Concurrency**:
   - Tạo buổi họp `max_seats = 1`, chạy đồng thời 2 tác vụ `MeetingEnrollmentPort.enroll_trainee(...)` bằng `asyncio.gather(..., return_exceptions=True)` $\rightarrow$ chính xác 1 thành công, 1 nhận `CapacityExceededError`, ghế trống = `0`.
   - Kiểm chứng `transfer_trainee` thất bại khi buổi đích đầy sẽ rollback hoàn toàn, học viên giữ nguyên ghế buổi cũ.
   - Kiểm chứng `mark_excused_absence` giải phóng ghế trống, `revoke_excused_absence` chiếm lại ghế.
   - Kiểm chứng điểm danh ESP32/QR lũy đẳng (gửi 2 lần cùng `idempotency_key` chỉ ghi nhận 1 lần).
2. **Homework SSOT & Deadline Port**:
   - Tạo bài tập, ghi nhận bài nộp, đánh giá SSOT trên `Homework` AggregateRoot, chấm điểm phát sinh `HomeworkGradedEvent`.
   - Gia hạn & khôi phục hạn nộp qua `HomeworkDeadlinePort` chỉ ảnh hưởng đúng assignee đó.
3. **Duty & Outbox Integration từ `meeting`**:
   - Tạo lịch trực gắn với `meeting_id`, chạy `enroll_trainee` $\rightarrow$ `TraineeEnrolledInMeetingEvent` vào Outbox $\rightarrow$ Worker relay gọi `OnTraineeEnrolledDutyHandler` thành công (và chạy lại không lỗi/trùng lặp).
   - Nộp minh chứng trực nhật $\rightarrow$ duyệt/từ chối $\rightarrow$ kiểm tra `DutyQueryPort`.
