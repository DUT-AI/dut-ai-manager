# Quickstart Validation Guide: Meeting Attendance, Permission Request & Check-in Refactor

**Feature**: `076-meeting-attendance-refactor`  
**References**: [spec.md](spec.md) | [data-model.md](data-model.md) | [contracts/meeting-attendance-api.md](contracts/meeting-attendance-api.md)

## Prerequisites

- Python 3.12+, PostgreSQL đang chạy với biến môi trường cấu hình trong `backend/.env`
- Node.js 20+ và `npm` cho `frontend/`
- Virtual environment của backend đã cài đủ phụ thuộc (`pytest`, `alembic`, `ruff`, `mypy`)

## Phase 1 Validation — Backend & Database Migration

### 1. Chạy Alembic Migration & Kiểm tra Rollback
```bash
cd backend
alembic upgrade head
alembic current
```
- **Expected**: Revision hiện tại là `048_refactor_meeting_attendance`, bảng `meeting_participants` có đầy đủ cột mới (`attendance_status`, `punctuality_status`, `check_in_method`, `is_manual_override`, `check_in_event_id`, `check_out_event_id`), ràng buộc duy nhất `uq_meeting_participants_meeting_user`, và không còn cột `status` / `client_event_id` cũ.

### 2. Chạy Kiểm thử Tự động (Unit + Integration + API)
```bash
cd backend
pytest tests/unit/meeting/ tests/api/meeting/ tests/unit/permission_request/ tests/unit/violation/ -v
```
- **Expected**: 100% test đạt, bao gồm các kịch bản bắt buộc:
  1. `AttendancePolicy`: ngưỡng ân hạn 5 phút (4p59s → `ON_TIME`, 5p01s → trễ), ma trận tổ hợp hợp lệ/bất hợp lệ, cửa sổ `[start_time - 30m, end_time]`.
  2. Check-in đa kênh (`FACE`, `CARD`, `ADMIN`) & Check-out: check-out giữ nguyên `LATE_EXCUSED`/`LATE_UNEXCUSED` và `check_in_method`, `check_in_event_id` không bị check-out ghi đè, quẹt thẻ lặp ở trạng thái `LATE_EXCUSED` không gửi trùng sự kiện.
  3. Đơn phép (`ABSENCE`, `LATE`, `CHANGE_MEETING`): chặn sau `start_time`, chặn ngoài danh sách, chặn trùng/xung đột, bảo toàn `role` khi đổi ca, hoàn tác/từ chối xóa `CHANGE_MEETING`, thẩm định lại khi khôi phục từ thùng rác.
  4. Job đối soát 23:59 & `AutomatedViolationHandler`: lọc đúng ngày lịch Việt Nam (kể cả buổi 06:00 sáng VN), tôn trọng `is_manual_override = True` (không ghi đè, không tạo vi phạm), format giờ trong lý do vi phạm theo `user.timezone` kèm nhãn offset (ví dụ `16:30 UTC+9`), và idempotent khi chạy lại.
  5. `CapacityMonitor` & `reminder` & `duty`: đếm đủ người `CHECKED_IN` đi trễ; không phạt quên đánh giá buổi học với người mới có đơn `LATE` nhưng chưa check-in.

### 3. Kiểm tra Linter & Static Type Check (Backend)
```bash
cd backend
ruff check app/ tests/
mypy app/meeting app/permission_request app/violation app/reminder app/duty
```
- **Expected**: 0 lỗi lint (bao gồm Ruff `DTZ` không naive datetime) và 0 lỗi typing.

## Phase 2 Validation — OpenAPI Type Sync & Frontend Build

### 1. Đồng bộ TypeScript Types từ OpenAPI Backend
Khởi động backend tại `http://127.0.0.1:8001`, sau đó chạy:
```bash
cd frontend
npm run generate:api
```
- **Expected**: `frontend/src/types/api.generated.d.ts` xuất hiện đầy đủ enum `AttendanceStatus`, `PunctualityStatus`, `CheckInMethod`, schema mới `ParticipantResponse`, `UpdateParticipantStatusRequest`, `BatchCheckInParticipantsRequest`.

### 2. Kiểm tra Biên dịch Production Frontend
```bash
cd frontend
npm run build
```
- **Expected**: Build thành công với 0 lỗi TypeScript và 0 lỗi bundle.

### 3. Kịch bản Kiểm tra Thủ công End-to-End trên Giao diện Web
1. Mở trang chi tiết buổi họp: xác nhận hiển thị tách bạch **Trạng thái hiện diện**, **Đánh giá chuyên cần**, **Phương thức check-in** (`Admin` / `Thẻ` / `Khuôn mặt`) và thẻ đơn xin trễ dự kiến cho người chưa đến.
2. Bấm **Điểm danh tất cả**: xác nhận gửi 1 request duy nhất tới `/participants/batch-check-in`, toàn bộ người `NOT_CHECKED_IN` (kể cả người có đơn `LATE` chưa đến, ngoại trừ người `ABSENT_EXCUSED`) chuyển sang `CHECKED_IN` + `ON_TIME` + `ADMIN` + dấu hiệu chỉnh tay.
3. Mở **Modal sửa trạng thái**: xác nhận chọn `ABSENT` chỉ cho phép `ABSENT_EXCUSED` / `ABSENT_UNEXCUSED`, lưu thành công và hiện chỉ báo đã chỉnh tay.
4. Mở **Modal tạo đơn xin phép**: xác nhận chỉ liệt kê các buổi họp chưa tới `start_time` và hiển thị thông báo rõ ràng nếu nộp trùng/xung đột.
