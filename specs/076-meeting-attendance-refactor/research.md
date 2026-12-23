# Phase 0 Research: Tái cấu trúc Quản lý Trạng thái Tham dự, Đơn phép Buổi họp và Check-in

**Feature**: `076-meeting-attendance-refactor`  
**Date**: 2026-12-10  
**Spec**: [spec.md](spec.md)

## 1. Thiết kế Mô hình Trạng thái 2 Chiều & Loại bỏ Cột `status` Cũ

- **Decision**: Thay thế hoàn toàn cột `status` (`ParticipantStatus` 7 giá trị) trên `meeting_participants` bằng 4 trường độc lập:
  1. `attendance_status: AttendanceStatus` (`NOT_CHECKED_IN`, `CHECKED_IN`, `CHECKED_OUT`, `ABSENT`) — không cho phép `NULL`, mặc định `NOT_CHECKED_IN`.
  2. `punctuality_status: PunctualityStatus` (`PENDING`, `ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED`, `ABSENT_EXCUSED`, `ABSENT_UNEXCUSED`) — không cho phép `NULL`, mặc định `PENDING` khi buổi họp chưa kết thúc và thành viên chưa check-in (trừ khi có đơn vắng `ABSENT_EXCUSED` hoặc Admin chốt tay).
  3. `check_in_method: CheckInMethod | None` (`ADMIN`, `CARD`, `FACE`) — cho phép `NULL` khi chưa check-in.
  4. `is_manual_override: bool` — mặc định `False`, bật `True` khi Admin/Trainer chỉnh tay hoặc điểm danh nhanh/hàng loạt.
- **Rationale**:
  - Giải quyết dứt điểm 3 lỗi cốt lõi: `LATE_EXCUSED` làm giả trạng thái đã check-in trước khi đến, `COMPLETED` xóa mất trạng thái đi trễ khi check-out, và `CapacityMonitor` bỏ sót người đi trễ.
  - Tuân thủ nghiêm **Constitution Principle X** (Zero Redundant Backward Compatibility & Immediate Removal of Legacy Columns): khảo sát cho thấy `zalo-mini-app` không tiêu thụ `ParticipantStatus`, toàn bộ consumer nằm trong `backend/` và `frontend/` thuộc phạm vi refactor trọn gói nên loại bỏ ngay cột cũ qua Alembic migration để không tạo dual-write hay nợ kỹ thuật.
- **Alternatives considered**:
  - *Giữ song song cột `status` cũ (dual-write) cho tương thích ngược*: Bị loại vì vi phạm Constitution X, tăng nguy cơ lệch đồng bộ giữa 2 cột và làm phức tạp mọi truy vấn.
  - *Tính động `punctuality_status` mỗi lần đọc (không lưu DB)*: Bị loại vì không lưu được quyết định chỉnh tay của Admin (`is_manual_override`), khó lọc/thống kê ở SQL và tốn thêm join `permission_requests` trên mọi màn hình danh sách.

## 2. Nguồn Chân lý Nghiệp vụ Duy nhất (`AttendancePolicy`) & Ranh giới giữa `meeting` và `permission_request`

- **Decision**:
  - Tạo Domain Service không trạng thái `AttendancePolicy` tại `backend/app/meeting/domain/attendance_policy.py` nắm giữ toàn bộ quy tắc nghiệp vụ:
    - Hằng số duy nhất `LATE_GRACE_MINUTES = 5` và `CHECK_IN_EARLY_WINDOW_MINUTES = 30`.
    - Ma trận kiểm tra hợp lệ `(attendance_status, punctuality_status)`.
    - Quy tắc cửa sổ check-in (`start_time - 30m <= check_in_time <= end_time`).
    - Quy tắc đánh giá chuyên cần lúc check-in, lúc đối soát cuối ngày, và lúc đơn phép thay đổi.
  - Loại bỏ toàn bộ các hàm mutate chéo ORM `MeetingParticipant` khỏi `PermissionRequestRepository` (`mark_participant_excused`, `mark_participant_late_excused`, `revert_participant_excused`). Thay vào đó, `AbsenceStrategy` và `LateStrategy` nhận `ParticipantRepository` qua Dishka DI và gọi các phương thức domain trên `MeetingParticipant` + `AttendancePolicy`.
- **Rationale**:
  - Tuân thủ **Constitution Principle I** (DDD Boundaries), **Principle IX** (Pure Composition & Domain Services) và **Principle XIX** (SSOT & Zero Fallback Logic).
  - Loại bỏ hoàn toàn mâu thuẫn 0 phút vs 5 phút giữa `MeetingParticipant.record_check_in` và `Meeting.is_late`.
- **Alternatives considered**:
  - *Đặt toàn bộ logic vào các Use Case*: Bị loại vì sẽ lặp lại điều kiện giữa `CheckInUseCase`, `CheckInWithCardUseCase`, `UpdateParticipantStatusUseCase`, `CheckMeetingAttendanceUseCase` và các Strategy đơn phép.

## 3. Hiển thị Trạng thái Đơn Xin Trễ Trước Khi Check-in (Không Làm Sai `attendance_status`)

- **Decision**:
  - Khi nộp đơn `LATE`, `attendance_status` vẫn giữ `NOT_CHECKED_IN` và `punctuality_status` giữ `PENDING`.
  - Khi đọc chi tiết buổi họp (`GetMeetingsUseCase.get_by_id` → `MeetingDetailResponse`), bổ sung trường đọc tùy chọn trên `ParticipantResponse`: `pending_permission_category: RequestCategory | None = None` và `expected_arrival_time: UtcDateTime | None = None` được nạp gọn bằng 1 truy vấn batch theo `meeting_id` từ `PermissionRequestRepository`.
- **Rationale**:
  - Người quản trị và giảng viên vẫn nhìn thấy rõ ngay trên danh sách buổi họp rằng học viên đã xin đi trễ (và giờ dự kiến đến là mấy giờ), trong khi toàn bộ số liệu check-in, công suất phòng và đánh giá buổi học vẫn tuyệt đối chính xác theo `attendance_status`.
- **Alternatives considered**:
  - *Không hiển thị thông tin đơn trễ ở bảng buổi họp*: Bị loại vì giảng viên cần biết học viên nào đã báo trễ để không hiểu nhầm là bỏ họp không phép khi chưa thấy mặt.

## 4. Tách biệt Idempotency Key & Đồng bộ Ngoại tuyến Check-in / Check-out

- **Decision**:
  - Đổi/di trú `client_event_id` thành `check_in_event_id` và thêm cột mới `check_out_event_id` (cả hai đều có index) trên `meeting_participants`.
  - `CheckOutUseCase` tính cửa sổ tìm buổi họp theo `check_out_dt` (khi client gửi `client_time` đồng bộ ngoại tuyến) thay vì `datetime.now(UTC)`.
  - Thêm ràng buộc duy nhất `UniqueConstraint("meeting_id", "user_id", name="uq_meeting_participants_meeting_user")` ở mức DB (kèm bước khử trùng dữ liệu lịch sử nếu tồn tại trước khi tạo constraint trong migration).
- **Rationale**:
  - Tuân thủ **Constitution Principle VI** (Idempotency & Network Resilience): check-out không ghi đè khóa chống trùng của check-in, đảm bảo retry check-in cũ không bao giờ bị xử lý lại.
- **Alternatives considered**:
  - *Tạo bảng riêng `attendance_event_logs` để lưu idempotency key*: Quá phức tạp so với quy mô hiện tại; mỗi participant trong một buổi họp chỉ có tối đa 1 sự kiện check-in và 1 sự kiện check-out nên 2 cột riêng biệt đủ đơn giản, nhanh và dễ truy vấn.

## 5. Ưu tiên Chỉnh tay Admin/Trainer, Điểm danh Hàng loạt và Job Đối soát 23:59

- **Decision**:
  - Khi Admin/Trainer chỉnh tay qua `PUT /meetings/{meeting_id}/participants/{user_id}/status` hoặc bấm điểm danh hàng loạt qua endpoint mới `POST /meetings/{meeting_id}/participants/batch-check-in`:
    - Ghi `is_manual_override = True` (trừ trường hợp Admin đặt lại về `NOT_CHECKED_IN` không kèm đánh giá vắng có phép, khi đó `is_manual_override = False` để trả về tự động).
    - Nếu chuyển sang `CHECKED_IN` / `CHECKED_OUT` mà trước đó chưa có `check_in_method`, gán `check_in_method = CheckInMethod.ADMIN`.
    - Endpoint `batch-check-in` mặc định gán `attendance_status = CHECKED_IN`, `punctuality_status = ON_TIME`, `check_in_method = ADMIN`, `is_manual_override = True`, `check_in_at = meeting.start_time` (hoặc mốc client gửi nếu muốn) cho tất cả thành viên đang `NOT_CHECKED_IN` và không bị `ABSENT_EXCUSED`.
  - Trong `CheckMeetingAttendanceUseCase` (chạy 23:59):
    - `MeetingRepository.get_by_date(target_date)` lọc theo khoảng UTC tương ứng với ngày lịch tổ chức `[00:00:00 Asia/Ho_Chi_Minh, 24:00:00 Asia/Ho_Chi_Minh)` thay vì `func.date(start_time) == target_date`.
    - Với mỗi participant, gọi `participant.finalize_attendance(...)`: nếu `is_manual_override == True`, bỏ qua hoàn toàn (không ghi đè, không phát sự kiện vi phạm).
    - `AutomatedViolationHandler` kiểm tra `violation_repo.exists_by_user_and_reason` trước khi tạo vi phạm để đảm bảo job chạy lại không tạo vi phạm trùng.
- **Rationale**:
  - Giải quyết trực tiếp yêu cầu ưu tiên chỉnh tay, chống phạt oan khi giảng viên điểm danh nhanh giữa/cuối buổi, tối ưu hiệu năng điểm danh hàng loạt (1 request thay vì N request), và sửa lỗi cắt ngày UTC.
- **Alternatives considered**:
  - *Tạo đơn phép tự động ngầm khi Admin chỉnh tay sang `ABSENT_EXCUSED`/`LATE_EXCUSED`*: Bị loại vì làm nhiễu dữ liệu đơn xin phép của học viên (tính sai số đơn xin phép trong tháng của học viên).

## 6. Định dạng Thời gian Theo Múi giờ Cá nhân Kèm Nhãn Offset Trong Lý do Vi phạm

- **Decision**:
  - Bổ sung helper thuần `format_user_time_with_offset(dt: datetime, user_timezone: str, time_fmt: str = "%H:%M") -> str` vào `backend/app/shared/domain/datetime_types.py`.
  - Helper quy đổi `dt` sang `ZoneInfo(user_timezone)` bằng `to_user_time` và trích xuất offset thực tế tại thời điểm đó (hỗ trợ cả giờ mùa hè DST và múi giờ lẻ như `UTC+5:30`), trả về chuỗi như `16:30 UTC+9` hoặc `14:30 UTC+7`.
  - Inject `UserRepository` (bắt buộc, không `None` — Constitution XIV) vào `AutomatedViolationHandler` qua `ViolationModuleProvider` để lấy `user.timezone` khi tạo lý do vi phạm đi trễ quá giờ xin phép.
- **Rationale**:
  - Đảm bảo tính nhất quán tuyệt đối với tính năng `075-user-timezone-setting` và **Constitution Principle III & XIV**: học viên ở múi giờ khác đọc đúng giờ của mình, đồng thời Admin ở Việt Nam nhìn vào nhãn `UTC+9` biết ngay ngữ cảnh múi giờ mà không nhầm lẫn.
- **Alternatives considered**:
  - *Ghi cứng giờ Việt Nam (`UTC+7`) trong chuỗi lý do*: Bị loại theo quyết định người dùng vì gây nhầm lẫn cho thành viên ở múi giờ khác.

## 7. Kiểm soát Quyền Truy cập Check-in / Check-out & Độ dài Revision ID Alembic

- **Decision**:
  - Khôi phục bắt buộc `hasPermission(MeetingPermission.CHECK_IN)` trên `POST /meetings/check-in` và `POST /meetings/check-out` (đồng bộ với `POST /meetings/check-in-with-card`).
  - Đặt tên Alembic revision mới là `048_refactor_meeting_attendance` (31 ký tự, ≤ 32 ký tự theo yêu cầu `alembic_version.version_num VARCHAR(32)` trong Constitution), `down_revision = "047_drop_legacy_hw_file_url"`.
- **Rationale**:
  - Đóng lỗ hổng bảo mật không xác thực trên hai endpoint check-in/check-out hiện đang bị comment out, và đảm bảo migration chạy an toàn trên PostgreSQL staging/production.
- **Alternatives considered**:
  - *Giữ public endpoint không auth cho check-in*: Bị loại vì vi phạm Security & Compliance Standards trong Constitution.
