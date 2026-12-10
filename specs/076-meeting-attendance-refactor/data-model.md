# Data Model: Tái cấu trúc Trạng thái Tham dự, Đơn phép Buổi họp và Check-in

**Feature**: `076-meeting-attendance-refactor`  
**Date**: 2026-12-10  
**Spec**: [spec.md](spec.md)

## 1. Domain Value Objects & Enums (`app.meeting.domain.value_objects`)

### 1.1 `AttendanceStatus` (Trạng thái hiện diện thực tế)
| Giá trị | Ý nghĩa nghiệp vụ |
|---|---|
| `NOT_CHECKED_IN` | Chưa điểm danh / chưa đến buổi họp (mặc định khi mới thêm vào buổi họp) |
| `CHECKED_IN` | Đã điểm danh và đang có mặt trong buổi họp |
| `CHECKED_OUT` | Đã rời buổi họp / hoàn thành buổi họp |
| `ABSENT` | Đã chốt vắng mặt (sau khi buổi họp kết thúc không check-in hoặc Admin đánh dấu vắng) |

### 1.2 `PunctualityStatus` (Đánh giá chuyên cần — `NOT NULL`, mặc định `PENDING`)
| Giá trị | Ý nghĩa nghiệp vụ |
|---|---|
| `PENDING` | Chưa đánh giá — mặc định khi buổi họp chưa kết thúc và thành viên chưa check-in, chưa có đơn `ABSENCE` hay chỉnh tay |
| `ON_TIME` | Tham gia đúng giờ (`check_in_at <= start_time + 5 phút` hoặc `require_check_in = False`) |
| `LATE_EXCUSED` | Đi trễ có phép (có đơn `LATE` hợp lệ và `check_in_at <= expected_arrival`, hoặc Admin đặc cách) |
| `LATE_UNEXCUSED` | Đi trễ không phép (không có đơn `LATE`, hoặc đến trễ hơn giờ dự kiến trong đơn `LATE`) |
| `ABSENT_EXCUSED` | Vắng có phép (có đơn `ABSENCE` hợp lệ hoặc Admin đặc cách) |
| `ABSENT_UNEXCUSED` | Vắng không phép |

### 1.3 `CheckInMethod` (Phương thức điểm danh)
| Giá trị | Ý nghĩa nghiệp vụ |
|---|---|
| `ADMIN` | Admin / Trainer điểm danh nhanh, điểm danh hàng loạt hoặc chỉnh tay sang có mặt |
| `CARD` | Học viên / Thành viên quẹt mã thẻ (`POST /meetings/check-in-with-card`) |
| `FACE` | Hệ thống nhận diện khuôn mặt / gửi ảnh điểm danh (`POST /meetings/check-in`) |
| `None` | Thành viên chưa từng check-in |

### 1.4 `AttendanceFinalizationResult` (Value Object kết quả chốt 23:59)
- `skipped_by_manual_override: bool`
- `should_publish_absence: bool`
- `should_publish_late: bool`
- `attendance_status: AttendanceStatus`
- `punctuality_status: PunctualityStatus`

---

## 2. Ma trận Tổ hợp Hợp lệ (`AttendancePolicy.validate_status_combination`)

| `attendance_status` | `punctuality_status` hợp lệ | Ràng buộc bổ sung |
|---|---|---|
| `NOT_CHECKED_IN` | `PENDING`, `ABSENT_EXCUSED` | `check_in_at = None`, `check_out_at = None`, `check_in_method = None` |
| `CHECKED_IN` | `ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED` | `check_in_at` bắt buộc có; `check_out_at = None`; `check_in_method` bắt buộc có |
| `CHECKED_OUT` | `ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED` | `check_in_at` và `check_out_at` bắt buộc có (`check_out_at >= check_in_at`); `check_in_method` bắt buộc có |
| `ABSENT` | `ABSENT_EXCUSED`, `ABSENT_UNEXCUSED` | `check_in_at = None`, `check_out_at = None`, `check_in_method = None` |

Mọi tổ hợp ngoài bảng trên (ví dụ `NOT_CHECKED_IN + LATE_EXCUSED`, `CHECKED_IN + ABSENT_EXCUSED`, `ABSENT + ON_TIME`, `CHECKED_OUT + PENDING`) đều bị `AttendancePolicy` từ chối ngay lập tức với lỗi nghiệp vụ rõ ràng.

---

## 3. Domain Entity Updates

### 3.1 `MeetingParticipant` (`app.meeting.domain.participant`)
| Trường | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `id` | `int \| None` | Không (trước khi lưu) | Khóa chính |
| `meeting_id` | `int \| None` | Có (khi lưu) | FK tới `meetings.id` |
| `user_id` | `int` | Có | FK tới `users.id` |
| `role` | `ParticipantRole` | Có | `TRAINER` hoặc `TRAINEE` |
| `attendance_status` | `AttendanceStatus` | Có | Mặc định `NOT_CHECKED_IN` |
| `punctuality_status` | `PunctualityStatus` | Có | Mặc định `PENDING` (`NOT NULL`) |
| `check_in_method` | `CheckInMethod \| None` | Không | `ADMIN` / `CARD` / `FACE` / `None` |
| `is_manual_override` | `bool` | Có | Mặc định `False`; `True` khi Admin/Trainer chỉnh tay |
| `check_in_at` | `datetime \| None` | Không | UTC-aware |
| `check_out_at` | `datetime \| None` | Không | UTC-aware |
| `link_image` | `str \| None` | Không | URL ảnh điểm danh (nếu có) |
| `check_in_event_id` | `str \| None` | Không | Idempotency key riêng cho check-in |
| `check_out_event_id` | `str \| None` | Không | Idempotency key riêng cho check-out |
| `user` | `UserRef \| None` | Không | Snapshot danh tính user |

> Loại bỏ hoàn toàn thuộc tính `status: ParticipantStatus` và `client_event_id` cũ (Constitution X).

### 3.2 `Meeting` (`app.meeting.domain.meeting`)
- `is_late(check_in_time)` ủy quyền trực tiếp cho `AttendancePolicy.is_late(self, check_in_time)` (thống nhất ngưỡng 5 phút và tôn trọng `require_check_in`).
- `calculate_available_seats(max_seats, absence_user_ids)` tiếp tục trừ những participant có đơn `ABSENCE` hợp lệ (hoặc `punctuality_status == ABSENT_EXCUSED`).

---

## 4. Database Schema & Migration (`048_refactor_meeting_attendance`)

**Revision ID**: `048_refactor_meeting_attendance` (31 ký tự ≤ 32 ký tự)  
**Down Revision**: `047_drop_legacy_hw_file_url`

### Bảng `meeting_participants` — Các thay đổi cột & ràng buộc
| Thao tác | Chi tiết |
|---|---|
| Khử trùng dữ liệu | Trước khi thêm unique constraint, nếu có nhiều dòng cùng `(meeting_id, user_id)`, giữ lại 1 dòng ưu tiên có `check_in_at IS NOT NULL`, sau đó `id` lớn nhất; xóa các dòng thừa |
| Thêm ràng buộc | `UniqueConstraint("meeting_id", "user_id", name="uq_meeting_participants_meeting_user")` |
| Thêm cột | `attendance_status VARCHAR(30) NOT NULL DEFAULT 'NOT_CHECKED_IN'` (kèm index `ix_meeting_participants_attendance_status`) |
| Thêm cột | `punctuality_status VARCHAR(30) NOT NULL DEFAULT 'PENDING'` (kèm index `ix_meeting_participants_punctuality_status`) |
| Thêm cột | `check_in_method VARCHAR(20) NULL` |
| Thêm cột | `is_manual_override BOOLEAN NOT NULL DEFAULT FALSE` |
| Đổi tên cột | `RENAME COLUMN client_event_id TO check_in_event_id` (đổi tên index tương ứng thành `ix_meeting_participants_check_in_event_id`) |
| Thêm cột | `check_out_event_id VARCHAR(255) NULL` (kèm index `ix_meeting_participants_check_out_event_id`) |
| Xóa cột cũ | Xóa `status` sau khi nội suy dữ liệu xong |

### Quy tắc Nội suy Dữ liệu Lịch sử trong `upgrade()`
1. `check_in_event_id` giữ nguyên giá trị nhờ `RENAME COLUMN` từ `client_event_id`.
2. `check_in_method`:
   - Nếu `check_in_at IS NOT NULL` và `link_image IS NOT NULL` → `'FACE'`
   - Nếu `check_in_at IS NOT NULL` và `link_image IS NULL` → `'ADMIN'` (giá trị lịch sử mặc định cho bản ghi cũ không có ảnh để đảm bảo invariant mọi bản ghi có `check_in_at` đều có `check_in_method`)
   - Nếu `check_in_at IS NULL` → `NULL`
3. Ánh xạ `status` cũ → `(attendance_status, punctuality_status)`:
   - `NOT_JOINED` → `('NOT_CHECKED_IN', 'PENDING')`
   - `JOINED` → `('CHECKED_IN', 'ON_TIME')` (nếu `check_in_at IS NULL` thì bù `check_in_at = meetings.start_time` và `check_in_method = 'ADMIN'`)
   - `COMPLETED` → `('CHECKED_OUT', CASE WHEN check_in_at IS NOT NULL AND meetings.require_check_in = TRUE AND check_in_at > meetings.start_time + INTERVAL '5 minutes' THEN 'LATE_UNEXCUSED' ELSE 'ON_TIME' END)`
   - `LATE_EXCUSED` & `check_in_at IS NOT NULL` → `(CASE WHEN check_out_at IS NOT NULL THEN 'CHECKED_OUT' ELSE 'CHECKED_IN' END, 'LATE_EXCUSED')`
   - `LATE_EXCUSED` & `check_in_at IS NULL` → `(CASE WHEN meetings.end_time < NOW() THEN 'ABSENT' ELSE 'NOT_CHECKED_IN' END, CASE WHEN meetings.end_time < NOW() THEN 'ABSENT_UNEXCUSED' ELSE 'PENDING' END)`
   - `LATE_UNEXCUSED` → `(CASE WHEN check_out_at IS NOT NULL THEN 'CHECKED_OUT' ELSE 'CHECKED_IN' END, 'LATE_UNEXCUSED')`
   - `ABSENT_EXCUSED` → `(CASE WHEN meetings.end_time < NOW() THEN 'ABSENT' ELSE 'NOT_CHECKED_IN' END, 'ABSENT_EXCUSED')`, đặt `check_in_at = NULL`, `check_out_at = NULL`, `check_in_method = NULL`
   - `ABSENT_UNEXCUSED` → `('ABSENT', 'ABSENT_UNEXCUSED')`, đặt `check_in_at = NULL`, `check_out_at = NULL`, `check_in_method = NULL`
4. `downgrade()` khôi phục lại cột `status` và `client_event_id`, map ngược từ `(attendance_status, punctuality_status)`, rồi xóa các cột mới và unique constraint.

---

## 5. Vòng đời Chuyển trạng thái (State Transitions)

```mermaid
stateDiagram-v2
    [*] --> NOT_CHECKED_IN : Tạo Meeting / Thêm Participant

    NOT_CHECKED_IN --> CHECKED_IN : Check-in (FACE / CARD / ADMIN)\n[tính ON_TIME / LATE_EXCUSED / LATE_UNEXCUSED]
    NOT_CHECKED_IN --> ABSENT : Job 23:59 (không override)\n[ABSENT_EXCUSED / ABSENT_UNEXCUSED]
    NOT_CHECKED_IN --> ABSENT : Admin chỉnh tay\n[is_manual_override = True]

    CHECKED_IN --> CHECKED_OUT : Check-out / Job 23:59 auto-checkout\n[GIỮ NGUYÊN punctuality_status & check_in_method]
    CHECKED_IN --> NOT_CHECKED_IN : Admin hủy điểm danh\n[xóa mốc giờ, method, override=False]

    CHECKED_OUT --> NOT_CHECKED_IN : Admin hủy điểm danh\n[xóa mốc giờ, method, override=False]
    ABSENT --> CHECKED_IN : Admin chỉnh tay sang có mặt\n[is_manual_override = True, method = ADMIN]
```

### Tương tác với Đơn phép (`PermissionRequest`)
| Sự kiện đơn phép | Điều kiện tiền kiểm (`validate`) | Tác động lên `MeetingParticipant` |
|---|---|---|
| Tạo `ABSENCE` | `now < start_time`; user là participant; `attendance_status == NOT_CHECKED_IN`; không có đơn `ABSENCE`/`LATE` đang hiệu lực cùng meeting | Nếu chưa `is_manual_override`: giữ `attendance_status = NOT_CHECKED_IN`, đặt `punctuality_status = ABSENT_EXCUSED` |
| Tạo `LATE` | `now < start_time`; `start_time < expected_arrival <= end_time`; user là participant; `attendance_status == NOT_CHECKED_IN`; không có đơn `ABSENCE`/`LATE` đang hiệu lực cùng meeting | **Không đổi** `attendance_status` (`NOT_CHECKED_IN`) và `punctuality_status` (`PENDING`); đối soát thực tế lúc check-in |
| Tạo `CHANGE_MEETING` | `now < old_meeting.start_time` và `now < new_meeting.start_time`; user là participant ở `old_meeting` với `attendance_status == NOT_CHECKED_IN`; `new_meeting` còn ghế trống (với lock) | Xóa khỏi `old_meeting`, hủy mềm đơn `ABSENCE`/`LATE` tại `old_meeting`, thêm vào `new_meeting` với đúng `role` gốc (`TRAINER`/`TRAINEE`) và `NOT_CHECKED_IN` |
| Xóa `ABSENCE` / `LATE` | Hợp lệ | Nếu chưa `is_manual_override`: tính lại `punctuality_status` qua `AttendancePolicy.recompute_after_permission_change` (tuyệt đối giữ nguyên `attendance_status`, `check_in_at`, `check_in_method`) |
| Xóa `CHANGE_MEETING` | Chỉ cho phép nếu `now < old_meeting.start_time`, `now < new_meeting.start_time`, và participant ở `new_meeting` đang `NOT_CHECKED_IN`; nếu vi phạm → 400 | Kiểm tra chỗ trống ở `old_meeting` (với lock), xóa khỏi `new_meeting`, khôi phục participant về `old_meeting` giữ nguyên `role` |
| Khôi phục (`restore`) | Chạy lại đầy đủ `strategy.validate(entity)` trên đơn đã xóa mềm; nếu không đạt → 400 | Khôi phục `is_deleted = False` và gọi lại `await strategy.on_created(...)` |
