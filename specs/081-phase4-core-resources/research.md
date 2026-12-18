# Nghiên cứu Kỹ thuật (Phase 0): PHA 4 — Tầng Tài nguyên Nghiệp vụ Gốc (`meeting`, `homework`, `duty`)

**Feature**: `081-phase4-core-resources` | **Date**: 2026-12-16

## 1. Self-Contained Roster & Concurrency-Safe Capacity trong `meeting`

- **Decision**: Hiện thực hóa đầy đủ lược đồ `051_meeting_self_roster_v2` trên `Meeting` AggregateRoot (`meetings.version`, `meeting_participants.has_excused_absence`, `meeting_participants.excused_late_until`).
  - **Công thức tính ghế trống 100% nội bộ**: `occupied = COUNT(meeting_participants WHERE meeting_id = :id AND role = 'TRAINEE' AND has_excused_absence = FALSE AND is_deleted = FALSE)`, `available_seats = max(0, max_seats - occupied)` — **xóa sổ hoàn toàn mọi tham chiếu tới `PermissionRequestRepository`**.
  - **Kiểm soát đồng thời (Race-Condition Guard)**: Mọi thao tác thay đổi ghế ngồi qua `MeetingEnrollmentPort` (`enroll_trainee`, `transfer_trainee`, `cancel_trainee_enrollment`, `revert_transfer`, `mark_excused_absence`, `revoke_excused_absence`) khóa hàng `SELECT ... FROM meetings WHERE id = :id FOR UPDATE` (khi chuyển ca giữa 2 buổi `source` và `target`, luôn khóa theo thứ tự `min(id), max(id)` để chống deadlock) kết hợp tăng `meetings.version` (Optimistic Lock check) bên trong cùng `AsyncUnitOfWork`.
- **Rationale**: Ngăn chặn tuyệt đối hiện tượng 2 request ghi danh cùng lúc làm âm ghế trống, đồng thời đảm bảo `transfer_trainee` nguyên tử (nếu buổi đích hết chỗ thì rollback hoàn toàn, không mất ghế buổi cũ).
- **Alternatives considered**: Chỉ kiểm tra ở tầng ứng dụng bằng Python count — bị loại bỏ vì dễ race-condition dưới tải đồng thời.

## 2. Cô lập ORM & Bổ sung Cổng Tra cứu Thẻ Điểm danh (`check_in_card_code`)

- **Decision**:
  - Xóa toàn bộ import/relationship chéo module trong ORM models của `meeting` (`UserModel`), `homework` (nếu có), và `duty` (`Meeting`, `UserModel`).
  - Mở rộng an toàn `UserQueryPort` trong `backend/app/user/contracts.py` (và hiện thực hóa trong `SqlUserQueryPort`) thêm `get_summary_by_card_code(card_code: str) -> UserSummaryDto | None` để `meeting` xử lý điểm danh thẻ ESP32 (`checkin_with_card`) hoàn toàn qua `app.user.contracts` mà không vi phạm ranh giới module `user`.
  - Trong `duty/infrastructure/model.py`, thay thế `checklist: Mapped[list[dict]]` bằng SQLAlchemy `TypeDecorator` định kiểu mạnh (`DutyChecklistJSON` $\rightarrow$ `list[DutyChecklistItem]`) tuân thủ Hiến pháp Nguyên tắc XVII.
- **Rationale**: Đảm bảo 100% tuân thủ `tach.toml` và Hiến pháp XIII/XVII mà không làm mất tính năng điểm danh thẻ ESP32.

## 3. Tách bạch CQRS & SSOT cho `homework` và Worker Sync

- **Decision**:
  - Tách toàn bộ `homework/application/*_use_case.py` thành `application/commands/` (ghi qua `AsyncUnitOfWork` + `DomainError`) và `application/queries/` (Pure Async SQL Projection trả về frozen DTOs, làm giàu tên/email học viên qua `UserQueryPort` & `TeamQueryPort`).
  - Giữ vững SSOT đánh giá hoàn thành bài nộp trên `Homework` AggregateRoot (tuân thủ Hiến pháp Nguyên tắc XIX — 0 nhánh fallback hai đường, 0 `hasattr`/`getattr`).
  - Tác vụ đồng bộ bài tập từ hệ thống Quiz/Game bên ngoài (`quiz_api.py` chuyển sang `httpx.AsyncClient` bất đồng bộ) có thể được kích hoạt bất đồng bộ qua Outbox/Worker hoặc chạy async không chặn event loop; quét quá hạn nộp bài (`check_overdue_homework`) chạy trên Leader Worker (`WorkerCronCoordinator`) và ghi `HomeworkOverdueDetectedEvent` vào Outbox.
  - Hiện thực hóa `HomeworkQueryPort` và `HomeworkDeadlinePort` (`extend_assignee_deadline`, `restore_assignee_deadline`) để mở cổng cho `permission_request` ở Pha 5.
- **Rationale**: Loại bỏ hoàn toàn I/O đồng bộ (`requests` / `Session`), cô lập lỗi từ hệ thống ngoài và giữ nguyên độ chính xác của SSOT.

## 4. `duty` Outbox Consumers & Giải phóng `permission_request`

- **Decision**:
  - Di cư `duty` sang `application/commands/`, `application/queries/`, `application/event_handlers/`.
  - Đăng ký 2 Outbox Consumers mới trên `app/worker/main.py`:
    1. `meeting.trainee_enrolled.v1` (`TraineeEnrolledInMeetingEvent`) $\rightarrow$ `OnTraineeEnrolledDutyHandler`: kiểm tra `DutyQueryPort` / lịch trực gắn với `meeting_id`, gửi thông báo nhắc trực nhật phòng Lab cho học viên mới qua `AsyncNotificationDispatcher` + `UserQueryPort` (lũy đẳng).
    2. `meeting.schedule_updated.v1` (`MeetingScheduleUpdatedEvent`) $\rightarrow$ `OnMeetingScheduleUpdatedDutyHandler`: đồng bộ ngày/giờ lịch trực gắn với `meeting_id` (nếu có) và thông báo cho nhóm phụ trách qua `AsyncNotificationDispatcher`.
  - Xóa bỏ `backend/app/duty/notification_handler.py` cũ (dùng static `EventBus`).
- **Rationale**: Hoàn thành mục tiêu kiến trúc tách hẳn trách nhiệm nhắc trực nhật khỏi `permission_request`, chuyển sang giao tiếp hướng sự kiện 100% qua Outbox + Worker.

## 5. SSE Real-time Check-in & Leader Worker Cron Jobs

- **Decision**:
  - **SSE (`meeting`)**: Dùng Redis Pub/Sub (`redis.asyncio`) hoặc in-process async channel bridge phát sự kiện check-in từ `ParticipantCheckedInEvent` / CommandHandler tới các client SSE đang kết nối mà không phụ thuộc static `EventBus` đã xóa ở Pha 2.
  - **Leader Worker Cron Jobs (`app/worker/main.py`)**: Đăng ký 4 cron jobs định kỳ trên `WorkerCronCoordinator` (chỉ chạy trên 1 Leader Worker duy nhất):
    1. `meeting_attendance_end_of_day`: Quét vắng không phép / đi trễ không phép $\rightarrow$ ghi `ParticipantUnexcusedAbsenceDetectedEvent` & `ParticipantUnexcusedLateDetectedEvent` vào Outbox.
    2. `meeting_evaluation_overdue`: Quét quá hạn đánh giá 24h $\rightarrow$ ghi `MeetingEvaluationOverdueDetectedEvent` vào Outbox.
    3. `homework_overdue_scan`: Quét bài tập quá hạn chưa nộp $\rightarrow$ ghi `HomeworkOverdueDetectedEvent` vào Outbox.
    4. `duty_overdue_scan`: Quét lịch trực nhật quá hạn chưa hoàn thành $\rightarrow$ ghi `DutyOverdueDetectedEvent` vào Outbox.
- **Rationale**: Loại bỏ hoàn toàn APScheduler trong Web Gateway, đảm bảo mọi sự kiện vi phạm tiềm năng đều đi qua Outbox với chứng cứ đầy đủ sẵn sàng cho Pha 5 (`violation`).
