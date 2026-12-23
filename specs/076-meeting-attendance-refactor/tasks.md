---

description: "Danh sách tác vụ triển khai cho tính năng Tái cấu trúc Trạng thái Tham dự, Đơn phép Buổi họp và Check-in"
---

# Tasks: Tái cấu trúc Quản lý Trạng thái Tham dự, Đơn phép Buổi họp và Check-in

**Input**: Design documents from `/specs/076-meeting-attendance-refactor/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/meeting-attendance-api.md](contracts/meeting-attendance-api.md), [quickstart.md](quickstart.md)

**Tests**: Bắt buộc bao gồm unit/integration/API tests theo Constitution Quality Gate 1 (mọi thay đổi Domain Entity, Use Case, Attendance 23:59, Capacity Monitor, Violation đều phải có kiểm thử tự động `pytest`).

**Organization**: Các tác vụ được tổ chức theo từng User Story và tuân thủ đúng lộ trình **Pha 1 (Backend hoàn chỉnh + kiểm thử đạt 100%) → Pha 2 (Đồng bộ OpenAPI & Frontend)**, không giữ lớp tương thích ngược giữa BE và FE (deploy chung 1 đợt).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác file, không phụ thuộc tác vụ chưa hoàn thành)
- **[Story]**: User Story tương ứng (`[US1]`, `[US2]`, `[US3]`, `[US4]`, `[US5]`)
- Mọi tác vụ đều ghi rõ đường dẫn file cụ thể và trích dẫn chính xác ràng buộc dữ liệu từ `data-model.md`

---

## Phase 1: Setup (Shared Utilities & Baseline)

**Purpose**: Bổ sung tiện ích định dạng múi giờ dùng chung và kiểm tra trạng thái test nền trước khi refactor.

- [X] T001 Thêm hàm thuần `format_user_time_with_offset(dt: datetime, user_timezone: str, time_fmt: str = "%H:%M") -> str` (quy đổi qua `to_user_time` và gắn nhãn offset thực tế như `16:30 UTC+9`, `14:30 UTC+7`, hỗ trợ cả offset lẻ như `UTC+5:30` và DST) trong `backend/app/shared/domain/datetime_types.py`
- [X] T002 [P] Viết unit test cho `format_user_time_with_offset` (kiểm tra `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, `America/New_York` có DST, `Asia/Kolkata` UTC+5:30) trong `backend/tests/unit/meeting/test_meeting_domain.py`

---

## Phase 2: Foundational — Backend Core Domain, ORM, Migration & Repositories (Blocking Prerequisites)

**Purpose**: Thiết lập nền tảng Single Source of Truth cho mô hình 2 chiều trạng thái (`attendance_status`, `punctuality_status`, `check_in_method`, `is_manual_override`), `AttendancePolicy`, schema DB mới và repository cốt lõi.

**⚠️ CRITICAL**: Toàn bộ User Story US1–US5 phụ thuộc hoàn toàn vào việc hoàn tất Phase 2.

- [X] T003 Thay thế `ParticipantStatus` cũ bằng 4 Value Object mới trong `backend/app/meeting/domain/value_objects.py`: `AttendanceStatus(StrEnum)` (`NOT_CHECKED_IN`, `CHECKED_IN`, `CHECKED_OUT`, `ABSENT`), `PunctualityStatus(StrEnum)` (`PENDING`, `ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED`, `ABSENT_EXCUSED`, `ABSENT_UNEXCUSED`), `CheckInMethod(StrEnum)` (`ADMIN`, `CARD`, `FACE`), và `AttendanceFinalizationResult(BaseModel)` (`skipped_by_manual_override: bool`, `should_publish_absence: bool`, `should_publish_late: bool`, `attendance_status: AttendanceStatus`, `punctuality_status: PunctualityStatus`)
- [X] T004 Tạo Domain Service không trạng thái `AttendancePolicy` trong `backend/app/meeting/domain/attendance_policy.py` với hằng số duy nhất `LATE_GRACE_MINUTES = 5`, `CHECK_IN_EARLY_WINDOW_MINUTES = 30`, và các phương thức: `validate_status_combination` (ma trận hợp lệ: `NOT_CHECKED_IN` ↔ `{PENDING, ABSENT_EXCUSED}`, `CHECKED_IN`/`CHECKED_OUT` ↔ `{ON_TIME, LATE_EXCUSED, LATE_UNEXCUSED}`, `ABSENT` ↔ `{ABSENT_EXCUSED, ABSENT_UNEXCUSED}`), `is_within_check_in_window` (`start_time - 30m <= check_in_time <= end_time`), `is_late` (trả `False` nếu `not require_check_in`, ngược lại `check_in_time > start_time + 5m`), `evaluate_check_in_punctuality`, `evaluate_absence_punctuality`, và `recompute_after_permission_change`
- [X] T005 Cập nhật entity `MeetingParticipant` trong `backend/app/meeting/domain/participant.py`: xóa `status` và `client_event_id`, thêm `attendance_status: AttendanceStatus = AttendanceStatus.NOT_CHECKED_IN`, `punctuality_status: PunctualityStatus = PunctualityStatus.PENDING`, `check_in_method: CheckInMethod | None = None`, `is_manual_override: bool = False`, `check_in_event_id: str | None = None`, `check_out_event_id: str | None = None`; cài đặt các method `record_check_in`, `record_check_out` (chỉ đổi `CHECKED_IN` → `CHECKED_OUT`, giữ nguyên `punctuality_status` và `check_in_method`), `apply_manual_override`, `reset_to_not_checked_in`, `apply_permission_state`, và `finalize_attendance` ủy quyền 100% cho `AttendancePolicy`
- [X] T006 [P] Cập nhật `Meeting.is_late()` ủy quyền cho `AttendancePolicy.is_late()` trong `backend/app/meeting/domain/meeting.py`, và cập nhật re-export trong `backend/app/meeting/domain/entity.py` cùng `backend/app/meeting/domain/__init__.py`
- [X] T007 Cập nhật ORM `MeetingParticipant` trong `backend/app/meeting/infrastructure/model.py`: thêm `UniqueConstraint("meeting_id", "user_id", name="uq_meeting_participants_meeting_user")`, thay thế `status` và `client_event_id` bằng `attendance_status: Mapped[AttendanceStatus]` (`String(30)`, `nullable=False`, `default=AttendanceStatus.NOT_CHECKED_IN`, indexed), `punctuality_status: Mapped[PunctualityStatus]` (`String(30)`, `nullable=False`, `default=PunctualityStatus.PENDING`, indexed), `check_in_method: Mapped[CheckInMethod | None]` (`String(20)`, `nullable=True`), `is_manual_override: Mapped[bool]` (`Boolean`, `nullable=False`, `default=False`), `check_in_event_id: Mapped[str | None]` (`String(255)`, `nullable=True`, indexed), `check_out_event_id: Mapped[str | None]` (`String(255)`, `nullable=True`, indexed), và cập nhật `to_entity()` / `from_entity()`
- [X] T008 Tạo Alembic migration `backend/alembic/versions/048_refactor_meeting_attendance.py` (`revision = "048_refactor_meeting_attendance"`, `down_revision = "047_drop_legacy_hw_file_url"`): khử trùng `(meeting_id, user_id)` nếu tồn tại trước khi tạo `uq_meeting_participants_meeting_user`, thêm 4 cột mới (`attendance_status`, `punctuality_status`, `check_in_method`, `is_manual_override`) + `check_out_event_id`, thực hiện `RENAME COLUMN client_event_id TO check_in_event_id`, nội suy dữ liệu lịch sử theo đúng bảng ánh xạ trong `data-model.md`, xóa cột `status` cũ, và cài đặt đầy đủ `downgrade()` đảo ngược an toàn
- [X] T009 Cập nhật `ParticipantRepository` trong `backend/app/meeting/infrastructure/repositories/participant_repository.py`: sửa `find_participation_in_time_window` và `find_all_participations_in_time_window` đóng cứng cửa sổ tại `ORMMeeting.end_time >= check_in_dt` (thay vì `end_time > window_start`), cập nhật `save`, `add_participant`, `bulk_create`, `sync_meeting_participants`, `update_participant_attendance` để ghi đầy đủ 6 cột mới thay cho `status`/`client_event_id`, và bỏ phương thức `check_out` tự gán cứng `COMPLETED` (lưu thông qua `save(participant)` sau khi gọi `participant.record_check_out`)
- [X] T010 [P] Cập nhật `MeetingRepository` trong `backend/app/meeting/infrastructure/repositories/meeting_repository.py`: sửa `get_by_date(target_date)` lọc theo khoảng UTC tương ứng ngày lịch tổ chức `[00:00:00 Asia/Ho_Chi_Minh, +1 day)` thay vì `func.date(ORMMeeting.start_time) == target_date`, và sửa `get_present_participants_count(now)` tính `start_of_day` theo `Asia/Ho_Chi_Minh` và lọc `ORMParticipant.attendance_status == AttendanceStatus.CHECKED_IN`
- [X] T011 [P] Dọn sạch ranh giới domain trong `backend/app/permission_request/infrastructure/repository.py`: xóa 3 hàm mutate chéo ORM `MeetingParticipant` (`mark_participant_excused`, `mark_participant_late_excused`, `revert_participant_excused`), thêm `get_active_meeting_requests(user_id: int, meeting_id: int, exclude_request_id: int | None = None)` sắp xếp `created_at DESC, id DESC`, thêm `get_active_meeting_requests_by_meeting(meeting_id: int)` (nạp batch cho `MeetingDetailResponse`), thêm `get_by_id_including_deleted(request_id: int)`, và cập nhật `get_requests_for_meetings` sắp xếp `created_at DESC, id DESC`

**Checkpoint**: Nền tảng domain SSOT, schema DB mới, migration và repositories đã hoàn thiện — bắt đầu triển khai từng User Story Backend.

---

## Phase 3: User Story 1 - Tách bạch trạng thái hiện diện, đánh giá chuyên cần và phương thức điểm danh (Priority: P1) 🎯 MVP

**Goal**: Toàn bộ hợp đồng đọc chi tiết buổi họp (`ParticipantResponse`, `MeetingDetailResponse`), công suất phòng (`CapacityMonitor`) và các module phụ thuộc (`reminder`, `duty`, `evaluation`) hoạt động chính xác trên mô hình 2 chiều mới + `check_in_method`, không còn lỗi nhầm lẫn người có đơn `LATE` chưa đến là đã tham gia.

**Independent Test**: Chạy unit tests kiểm tra ma trận trạng thái `AttendancePolicy`, mapping `ParticipantResponse` có `pending_permission_category`/`expected_arrival_time`, `CapacityMonitor` đếm đủ `CHECKED_IN` đi trễ, và `reminder`/`evaluation`/`duty` chỉ coi `CHECKED_IN`/`CHECKED_OUT` là đã tham dự.

### Implementation for User Story 1

- [X] T012 [P] [US1] Cập nhật `ParticipantResponse` (thay `status` bằng `attendance_status: AttendanceStatus`, `punctuality_status: PunctualityStatus`, `check_in_method: CheckInMethod | None = None`, `is_manual_override: bool = False`, `pending_permission_category: RequestCategory | None = None`, `expected_arrival_time: UtcDateTime | None = None`), `UpdateParticipantStatusRequest` (`attendance_status: AttendanceStatus`, `punctuality_status: PunctualityStatus`, `check_in_at: UtcDateTime | None = None`, `check_out_at: UtcDateTime | None = None`) và thêm `BatchCheckInParticipantsRequest` (`user_ids: list[int] | None = None`) trong `backend/app/meeting/schemas/participant_schemas.py` và re-export trong `backend/app/meeting/schemas/__init__.py`
- [X] T013 [P] [US1] Cập nhật `MeetingDetailResponse.from_domain` trong `backend/app/meeting/schemas/meeting_schemas.py` để nhận tùy chọn map đơn phép đang hiệu lực theo `user_id` và gắn `pending_permission_category` + `expected_arrival_time` vào từng `ParticipantResponse`
- [X] T014 [US1] Cập nhật `GetMeetingsUseCase` trong `backend/app/meeting/application/get_meetings_use_case.py` (inject `PermissionRequestRepository`), `backend/app/meeting/controllers/meeting_controller.py` (endpoint `GET /meetings/{meeting_id}`), và `backend/app/meeting/providers.py` để nạp batch đơn phép `ABSENCE`/`LATE` còn hiệu lực của buổi họp (1 query duy nhất, không N+1) khi trả về `MeetingDetailResponse`
- [X] T015 [P] [US1] Cập nhật `CheckEvaluationDeadlineJobUseCase._is_joined` trong `backend/app/meeting/application/check_evaluation_deadline_job_use_case.py` và `MeetingEvaluationTaskScanner` trong `backend/app/reminder/application/scanners/meeting_evaluation_scanner.py` chỉ tính học viên có `attendance_status in (AttendanceStatus.CHECKED_IN, AttendanceStatus.CHECKED_OUT)` (loại bỏ hoàn toàn lỗi phạt nhầm người mới nộp đơn `LATE` nhưng chưa check-in)
- [X] T016 [P] [US1] Cập nhật `UpcomingMeetingTaskScanner` trong `backend/app/reminder/application/scanners/upcoming_meeting_scanner.py` bỏ qua thành viên có `attendance_status in (CHECKED_IN, CHECKED_OUT, ABSENT)` hoặc `punctuality_status == PunctualityStatus.ABSENT_EXCUSED`
- [X] T017 [P] [US1] Cập nhật 3 consumer của `duty` để kiểm tra `attendance_status == AttendanceStatus.ABSENT` hoặc `punctuality_status == PunctualityStatus.ABSENT_EXCUSED` thay cho `ParticipantStatus.ABSENT_*` trong `backend/app/duty/notification_handler.py`, `backend/app/duty/application/check_overdue_duties_use_case.py`, và `backend/app/duty/application/submit_duty_evidence_use_case.py`

### Tests for User Story 1

- [X] T018 [P] [US1] Viết và cập nhật unit tests cho `AttendancePolicy` (ngưỡng 5 phút, ma trận hợp lệ/từ chối tổ hợp sai, cửa sổ check-in), `MeetingParticipant` và `Meeting.calculate_available_seats` trong `backend/tests/unit/meeting/test_meeting_domain.py`
- [X] T019 [P] [US1] Cập nhật unit tests cho `UpcomingMeetingTaskScanner`, `CheckEvaluationDeadlineJobUseCase` và `duty` (đặc biệt kịch bản user có đơn `LATE` nhưng `NOT_CHECKED_IN` không bị phạt quên đánh giá) trong `backend/tests/unit/meeting/test_upcoming_meeting_scanner.py`, `backend/tests/unit/meeting/test_meeting_evaluation.py`, và `backend/tests/unit/duty/test_duty_use_cases.py`

**Checkpoint**: User Story 1 hoàn thiện và tự kiểm thử độc lập đạt 100%.

---

## Phase 4: User Story 2 - Chuẩn hóa quy tắc nộp, xóa và khôi phục đơn phép buổi họp (Priority: P1)

**Goal**: Đóng toàn bộ lỗ hổng nghiệp vụ cho `ABSENCE`, `LATE`, `CHANGE_MEETING`: chặn nộp sau `start_time`, kiểm tra thành viên & chưa check-in, chống trùng/xung đột đơn, bảo toàn `role` khi đổi ca, xử lý xóa có hoàn tác/chặn khi quá hạn, và thẩm định lại toàn bộ điều kiện khi khôi phục từ thùng rác.

**Independent Test**: Chạy unit & API tests cho 3 strategy `ABSENCE`, `LATE`, `CHANGE_MEETING` cùng luồng `DeletePermissionRequestUseCase` và `RestorePermissionRequestUseCase` xác nhận mọi điều kiện biên đều chặn đúng và đồng bộ trạng thái participant nhất quán.

### Implementation for User Story 2

- [X] T020 [P] [US2] Refactor `AbsenceStrategy` trong `backend/app/permission_request/application/strategies/absence_strategy.py`: inject `ParticipantRepository` (không optional), siết `validate()` chặn khi `now >= meeting.start_time`, user không có trong `meeting.participants`, `participant.attendance_status != AttendanceStatus.NOT_CHECKED_IN`, hoặc đã có đơn `ABSENCE`/`LATE` đang hiệu lực; `on_created()` gọi `participant.apply_permission_state(...)` giữ `NOT_CHECKED_IN` + `ABSENT_EXCUSED` nếu chưa `is_manual_override`; `on_deleted()` gọi `AttendancePolicy.recompute_after_permission_change` (bảo toàn `check_in_at`/`attendance_status` thực tế)
- [X] T021 [P] [US2] Refactor `LateStrategy` trong `backend/app/permission_request/application/strategies/late_strategy.py`: inject `ParticipantRepository`, siết `validate()` chặn khi `now >= meeting.start_time` (thay vì `>= meeting.end_time`), user không phải participant, `attendance_status != NOT_CHECKED_IN`, đã có đơn `ABSENCE`/`LATE` đang hiệu lực, hoặc `arrival_time <= meeting.start_time` / `arrival_time > meeting.end_time`; `on_created()` KHÔNG đổi `attendance_status`/`punctuality_status` (giữ `NOT_CHECKED_IN` + `PENDING`); `on_deleted()` gọi `AttendancePolicy.recompute_after_permission_change` (nếu đã check-in trễ thì tính lại thành `LATE_UNEXCUSED`, giữ nguyên `attendance_status` và `check_in_at`)
- [X] T022 [P] [US2] Refactor `ChangeMeetingStrategy` trong `backend/app/permission_request/application/strategies/change_meeting_strategy.py`: siết `validate()` chặn nếu `now >= old_meeting.start_time` hoặc `now >= meeting_b.start_time`, hoặc user không có trong `old_meeting` / `old_participant.attendance_status != NOT_CHECKED_IN`; trong `on_created()` bảo toàn `old_participant.role` (`TRAINER`/`TRAINEE`) khi thêm vào `meeting_b` với `NOT_CHECKED_IN`/`PENDING`; cài đặt `on_deleted()` chỉ cho phép xóa khi cả hai buổi chưa bắt đầu, user ở `meeting_b` đang `NOT_CHECKED_IN` và `old_meeting` còn ghế (với lock) rồi hoàn tác chuyển ngược về `old_meeting` giữ nguyên `role`, ngược lại raise `HTTPException(400)`
- [X] T023 [US2] Cập nhật `DeletePermissionRequestUseCase` trong `backend/app/permission_request/application/delete_permission_request_use_case.py` (loại bỏ `try ... except Exception: pass`, xóa mềm trước hoặc truyền `exclude_request_id` để `on_deleted` tính lại chính xác theo các đơn còn lại, cho phép lỗi 400 từ `ChangeMeetingStrategy.on_deleted` trả ra client) và `RestorePermissionRequestUseCase` trong `backend/app/permission_request/application/restore_permission_request_use_case.py` (inject `PermissionStrategyRegistry`, tải bản ghi đã xóa qua `get_by_id_including_deleted`, chạy lại `strategy.validate(entity)`, khôi phục rồi gọi `await strategy.on_created(restored, entity.created_by)`)
- [X] T024 [US2] Cập nhật `backend/app/permission_request/controller.py` (chuyển endpoint restore sang `await uc.execute(request_id)` nếu cần) và đăng ký dependency mới (`ParticipantRepository`, `PermissionStrategyRegistry`) trong `backend/app/permission_request/providers.py`

### Tests for User Story 2

- [X] T025 [P] [US2] Cập nhật và bổ sung unit tests cho `AbsenceStrategy`, `LateStrategy`, `DeletePermissionRequestUseCase` và `RestorePermissionRequestUseCase` (chặn sau `start_time`, ngoài danh sách, đã check-in, trùng/xung đột đơn, xóa đơn `LATE` khi đã check-in không làm mất `CHECKED_IN`, khôi phục đơn hết hạn bị chặn) trong `backend/tests/unit/meeting/test_late_meeting_permission.py` và `backend/tests/unit/auth/test_permission_strategies.py`
- [X] T026 [P] [US2] Cập nhật và bổ sung unit/API tests cho `ChangeMeetingStrategy` (chặn khi buổi cũ đã bắt đầu/đã check-in, bảo toàn vai trò `TRAINER`, hoàn tác khi xóa trước `start_time`, từ chối xóa sau `start_time`, khôi phục kiểm tra lại chỗ trống) trong `backend/tests/unit/meeting/test_change_meeting_permission_request.py` và `backend/tests/api/meeting/test_change_meeting_api.py`

**Checkpoint**: User Story 2 hoàn thiện và toàn bộ kiểm thử đơn phép buổi họp đạt 100%.

---

## Phase 5: User Story 3 - Thống nhất luồng Check-in / Check-out đa phương thức và độ tin cậy đồng bộ (Priority: P2)

**Goal**: Đồng nhất 100% quy tắc điểm danh giữa `FACE`, `CARD`, và `CHECK_OUT`: đối soát đơn `LATE` ngay lúc check-in, đóng cửa sổ tại `end_time`, tách biệt `check_in_event_id`/`check_out_event_id`, hỗ trợ check-out offline theo `check_out_dt`, và khôi phục kiểm soát quyền `MeetingPermission.CHECK_IN`.

**Independent Test**: Chạy unit & API tests kiểm tra check-in ảnh (`FACE`), check-in thẻ (`CARD`) kể cả quẹt lặp khi `LATE_EXCUSED`, check-in sau `end_time` bị từ chối, check-out giữ nguyên `LATE_UNEXCUSED`/`check_in_method` và không ghi đè `check_in_event_id`, cùng xác thực quyền `401`/`403` trên `/check-in` và `/check-out`.

### Implementation for User Story 3

- [X] T027 [P] [US3] Cập nhật `CheckInUseCase` trong `backend/app/meeting/application/checkin_use_case.py`: inject `PermissionRequestRepository` (bắt buộc), kiểm tra `check_in_event_id` lũy đẳng, tra cứu đơn `LATE` còn hiệu lực của `(user_id, meeting_id)`, gọi `participant.record_check_in(meeting=meeting, check_in_time=check_in_dt, method=CheckInMethod.FACE, late_expected_arrival=..., image_url=image_url, event_id=client_event_id)`, và chỉ lưu + phát `ParticipantCheckedIn` khi thực sự check-in mới (không spam khi lặp)
- [X] T028 [P] [US3] Cập nhật `CheckInWithCardUseCase` trong `backend/app/meeting/application/checkin_with_card_use_case.py`: inject `PermissionRequestRepository` (bắt buộc), sửa điều kiện "đã điểm danh rồi" thành `participant.attendance_status in (AttendanceStatus.CHECKED_IN, AttendanceStatus.CHECKED_OUT)` (bao trùm cả `LATE_EXCUSED`), tra cứu đơn `LATE` còn hiệu lực, gọi `participant.record_check_in(..., method=CheckInMethod.CARD, late_expected_arrival=...)` và lưu qua `participant_repo.save(participant)`
- [X] T029 [P] [US3] Cập nhật `CheckOutUseCase` trong `backend/app/meeting/application/checkout_use_case.py`: tính cửa sổ tìm buổi họp quanh `check_out_dt` (hỗ trợ đồng bộ ngoại tuyến thay vì `now`), kiểm tra lũy đẳng bằng `participant.check_out_event_id`, gọi `participant.record_check_out(check_out_time=check_out_dt, event_id=client_event_id)` (bảo toàn `punctuality_status`, `check_in_method`, `check_in_event_id`), và lưu qua `participant_repo.save(participant)`
- [X] T030 [US3] Khôi phục bắt buộc `_: Annotated[CurrentUser, hasPermission(MeetingPermission.CHECK_IN)]` trên `POST /meetings/check-in` và `POST /meetings/check-out` trong `backend/app/meeting/controllers/attendance_controller.py`, đồng thời cập nhật DI bindings cho `CheckInUseCase` và `CheckInWithCardUseCase` trong `backend/app/meeting/providers.py`

### Tests for User Story 3

- [X] T031 [P] [US3] Cập nhật và bổ sung unit tests cho `CheckInUseCase` (`FACE`), `CheckInWithCardUseCase` (`CARD` + quẹt lặp `LATE_EXCUSED`), và `CheckOutUseCase` (giữ `punctuality_status`, tách `check_in_event_id`/`check_out_event_id`, offline `client_time`) trong `backend/tests/unit/meeting/test_meeting_use_cases.py`
- [X] T032 [P] [US3] Cập nhật API tests cho `/meetings/check-in`, `/meetings/check-in-with-card`, `/meetings/check-out` (bao gồm kiểm tra bắt buộc quyền `MeetingPermission.CHECK_IN` và cửa sổ đóng tại `end_time`) trong `backend/tests/api/meeting/test_meeting_api.py`

**Checkpoint**: User Story 3 hoàn thiện — mọi kênh check-in/check-out hoạt động nhất quán và có bảo vệ quyền truy cập.

---

## Phase 6: User Story 4 - Quyền ưu tiên chỉnh tay của Admin/Trainer và đối soát tự động 23:59 (Priority: P2)

**Goal**: Admin/Trainer chỉnh tay trạng thái hoặc điểm danh nhanh/hàng loạt trong 1 request (`check_in_method = ADMIN`, `is_manual_override = True`) luôn được tác vụ 23:59 tôn trọng tuyệt đối; tác vụ 23:59 quét đúng ngày Việt Nam, lũy đẳng không tạo vi phạm trùng, và lý do vi phạm đi trễ hiển thị đúng múi giờ cá nhân kèm offset (`user.timezone`).

**Independent Test**: Chạy unit & API tests kiểm tra `UpdateParticipantStatusUseCase`, `BatchCheckInParticipantsUseCase`, `CheckMeetingAttendanceUseCase` (chạy lặp + tôn trọng `is_manual_override`), và `AutomatedViolationHandler` với user ở múi giờ `Asia/Tokyo` (`UTC+9`) và `Asia/Ho_Chi_Minh` (`UTC+7`).

### Implementation for User Story 4

- [X] T033 [P] [US4] Refactor `UpdateParticipantStatusUseCase` trong `backend/app/meeting/application/update_participant_status_use_case.py`: nhận `attendance_status`, `punctuality_status`, `check_in_at`, `check_out_at`, inject `PermissionRequestRepository`, gọi `participant.apply_manual_override(...)` (xác thực ma trận hợp lệ qua `AttendancePolicy`, tự gán `check_in_method = CheckInMethod.ADMIN` nếu chuyển sang có mặt mà chưa có method, đặt `is_manual_override = True`; riêng reset về `NOT_CHECKED_IN` + `PENDING` thì xóa giờ/ảnh/method, đặt `is_manual_override = False` và đồng bộ lại `ABSENT_EXCUSED` nếu có đơn vắng)
- [X] T034 [P] [US4] Tạo Use Case đơn nhiệm mới `BatchCheckInParticipantsUseCase` trong `backend/app/meeting/application/batch_check_in_participants_use_case.py` (1 phương thức công khai `execute(meeting_id: int, user_ids: list[int] | None = None) -> list[MeetingParticipant]`): trong 1 transaction, điểm danh tất cả participant `NOT_CHECKED_IN` (bỏ qua `ABSENT_EXCUSED` khi `user_ids is None`, bao gồm cả học viên có đơn `LATE` chưa đến) sang `CHECKED_IN` + `ON_TIME` + `CheckInMethod.ADMIN` + `is_manual_override = True` + `check_in_at = min(now, meeting.start_time)` nếu trước giờ họp hoặc `meeting.start_time` nếu trong/sau giờ họp; export trong `backend/app/meeting/application/__init__.py`
- [X] T035 [US4] Thêm endpoint `POST /meetings/{meeting_id}/participants/batch-check-in` (bảo vệ bằng `CurrentUser` + `check_meeting_ownership`) và cập nhật `PUT /meetings/{meeting_id}/participants/{user_id}/status` trong `backend/app/meeting/controllers/attendance_controller.py`, kèm đăng ký DI trong `backend/app/meeting/providers.py`
- [X] T036 [US4] Refactor `CheckMeetingAttendanceUseCase` trong `backend/app/meeting/application/check_meeting_attendance_use_case.py`: inject `PermissionRequestRepository` để nạp đơn `ABSENCE`/`LATE` của buổi họp, ủy quyền toàn bộ quyết định cho `participant.finalize_attendance(...)` (tôn trọng tuyệt đối `is_manual_override == True`, tự checkout `CHECKED_IN` → `CHECKED_OUT` tại `end_time` mà giữ nguyên `punctuality_status`, chốt `ABSENT` + `ABSENT_EXCUSED`/`ABSENT_UNEXCUSED` nếu chưa check-in), lưu `participant` và chỉ phát `ParticipantAbsenceRecorded` / `ParticipantLateRecorded` khi không bị override và cần xử lý vi phạm; cập nhật `backend/app/meeting/providers.py`
- [X] T037 [US4] Refactor `AutomatedViolationHandler` trong `backend/app/violation/application/event_handlers.py` và `backend/app/violation/providers.py`: inject `UserRepository` và `ViolationRepository` (bắt buộc, không `None`), bỏ mọi đoạn tự ghi đè ngược `participant_repo.update_participant_status` trái quy tắc SSOT (trạng thái đã chốt bởi `CheckMeetingAttendanceUseCase`), kiểm tra `violation_repo.exists_by_user_and_reason` chống tạo vi phạm trùng khi job chạy lại, và format `late_req.start_time` trong lý do vi phạm bằng `format_user_time_with_offset(late_req.start_time, user.timezone)` (ví dụ `16:30 UTC+9`)

### Tests for User Story 4

- [X] T038 [P] [US4] Bổ sung unit tests cho `UpdateParticipantStatusUseCase`, `BatchCheckInParticipantsUseCase`, và `CheckMeetingAttendanceUseCase` (tôn trọng `is_manual_override`, buổi 06:00 sáng VN không bị lệch ngày UTC, chạy lại 2 lần không tạo trùng) trong `backend/tests/unit/meeting/test_meeting_use_cases.py` và API tests cho `PUT /status` + `POST /batch-check-in` trong `backend/tests/api/meeting/test_meeting_api.py`
- [X] T039 [P] [US4] Cập nhật và bổ sung unit tests cho `AutomatedViolationHandler` (kiểm tra format giờ theo `user.timezone` kèm offset `UTC+9` / `UTC+7` và idempotency chống trùng vi phạm) trong `backend/tests/unit/violation/test_violation_event_handlers.py`

**Checkpoint — Backend Gate (Bắt buộc đạt trước khi sang Frontend)**:
- [X] T040 Chạy kiểm định toàn bộ Pha 1 (Backend): chạy `pytest` toàn bộ test liên quan, `ruff check app/ tests/`, `mypy app/meeting app/permission_request app/violation app/reminder app/duty`, và kiểm tra `alembic upgrade head` trên `backend/`

---

## Phase 7: User Story 5 - Cập nhật đồng bộ giao diện người dùng (Frontend — Triển khai sau khi Backend đạt Gate) (Priority: P3)

**Goal**: Đồng bộ tự động kiểu TypeScript từ OpenAPI Backend và cập nhật toàn bộ giao diện quản lý buổi họp, modal sửa trạng thái 2 chiều, điểm danh hàng loạt 1 request, badge phương thức điểm danh (`Admin` / `Thẻ` / `Khuôn mặt`) và modal đơn xin phép khớp hoàn toàn với Backend mới.

**Independent Test**: Chạy `npm run generate:api` và `npm run build` đạt 0 lỗi TypeScript/bundle, sau đó xác minh thủ công 4 kịch bản end-to-end trên UI theo `quickstart.md`.

### OpenAPI Type Sync & Services (US5)

- [X] T041 [US5] Chạy `npm run generate:api` tại `frontend/` để tái sinh `frontend/src/types/api.generated.d.ts` từ OpenAPI của Backend mới (`AttendanceStatus`, `PunctualityStatus`, `CheckInMethod`, `ParticipantResponse`, `UpdateParticipantStatusRequest`, `BatchCheckInParticipantsRequest`)
- [X] T042 [US5] Cập nhật `frontend/src/features/meeting/types/meeting.types.ts` để derive toàn bộ type (`AttendanceStatus`, `PunctualityStatus`, `CheckInMethod`, `ParticipantResponse`, `UpdateParticipantStatusPayload`, `BatchCheckInParticipantsPayload`) từ `Schema<...>` sinh tự động và xóa bỏ `ParticipantStatus` cũ
- [X] T043 [P] [US5] Cập nhật `frontend/src/features/meeting/services/meeting.service.ts` (thêm `batchCheckInParticipants(meetingId, payload)`) và `frontend/src/features/meeting/hooks/useMeetings.ts` (thêm mutation hook `useBatchCheckInParticipants` kèm invalidate cache `meetingDetail`)

### UI Components — Meeting Attendance & Status (US5)

- [X] T044 [P] [US5] Tạo component mới `frontend/src/features/meeting/components/CheckInMethodBadge.tsx` hiển thị trực quan 3 phương thức điểm danh (`ADMIN` — Admin, `CARD` — Thẻ, `FACE` — Khuôn mặt) và export qua `frontend/src/features/meeting/components/index.ts` (hoặc export module tương ứng)
- [X] T045 [P] [US5] Refactor `frontend/src/features/meeting/components/ParticipantStatusTag.tsx` để hiển thị tách bạch trạng thái hiện diện (`attendance_status`), thẻ đánh giá chuyên cần (`punctuality_status`), nhãn đơn xin đi trễ chờ (`pending_permission_category === 'LATE'` kèm `expected_arrival_time` quy đổi giờ địa phương) và chỉ báo đã chỉnh tay (`is_manual_override`)
- [X] T046 [P] [US5] Refactor `frontend/src/features/meeting/components/EditParticipantStatusModal.tsx` cho phép chọn tách bạch `attendance_status` và `punctuality_status` với ràng buộc lọc option động theo ma trận hợp lệ (`NOT_CHECKED_IN` → `PENDING`/`ABSENT_EXCUSED`; `CHECKED_IN`/`CHECKED_OUT` → `ON_TIME`/`LATE_EXCUSED`/`LATE_UNEXCUSED`; `ABSENT` → `ABSENT_EXCUSED`/`ABSENT_UNEXCUSED`), kèm nhập `check_in_at` / `check_out_at` phù hợp
- [X] T047 [P] [US5] Cập nhật `frontend/src/features/meeting/components/ParticipantActionButtons.tsx` (kiểm tra đã check-in qua `attendance_status === 'CHECKED_IN' || attendance_status === 'CHECKED_OUT'`, điểm danh nhanh gửi `{ attendance_status: 'CHECKED_IN', punctuality_status: 'ON_TIME' }`, hủy điểm danh gửi `{ attendance_status: 'NOT_CHECKED_IN', punctuality_status: 'PENDING', check_in_at: null, check_out_at: null }`) và `frontend/src/features/meeting/components/MeetingBatchCheckInBanner.tsx` (lọc `attendance_status === 'NOT_CHECKED_IN' && punctuality_status !== 'ABSENT_EXCUSED'` và gọi 1 request duy nhất qua `useBatchCheckInParticipants`)
- [X] T048 [P] [US5] Cập nhật thống kê và bảng danh sách thành viên để dùng `attendance_status`, `punctuality_status` và hiển thị `CheckInMethodBadge` trong `frontend/src/features/meeting/components/MeetingStatsRow.tsx`, `frontend/src/features/meeting/components/MeetingParticipantsTab.tsx`, `frontend/src/features/meeting/components/participants/TraineeListTable.tsx`, `frontend/src/features/meeting/components/participants/TrainerListTable.tsx`, và `frontend/src/features/meeting/components/participants/ParticipantMobileList.tsx`

### UI Components — Meeting Permission Requests (US5)

- [X] T049 [P] [US5] Cập nhật `frontend/src/features/rbac/components/permissions/PermissionFormModal.tsx` và `frontend/src/features/users/components/PermissionRequestModal.tsx` để lọc danh sách buổi họp cho `ABSENCE`/`LATE`/`CHANGE_MEETING` chỉ hiển thị buổi họp chưa tới giờ bắt đầu (`dayjs().isBefore(dayjs(m.start_time))`), kiểm tra giờ dự kiến đến `LATE` nằm trong `(start_time, end_time]`, và hiển thị thông báo lỗi nghiệp vụ rõ ràng từ Backend khi có xung đột/quá hạn

**Checkpoint**: Toàn bộ Frontend đồng bộ 100% với Backend mới.

---

## Phase 8: Polish & Cross-Cutting Verification

**Purpose**: Rà soát sạch tham chiếu cũ toàn dự án và chạy kiểm định cuối cùng cả Backend & Frontend trước khi phát hành chung 1 đợt.

- [X] T050 Rà soát toàn repo (grep `ParticipantStatus`, `NOT_JOINED`, `client_event_id` trong `backend/app/` và `frontend/src/`) đảm bảo không còn bất kỳ tham chiếu legacy nào sót lại
- [X] T051 Chạy toàn bộ bộ kiểm thử và kiểm định chất lượng cuối cùng theo `specs/076-meeting-attendance-refactor/quickstart.md`: `pytest` (toàn bộ `backend/tests/`), `ruff check`, `mypy`, và `npm run build` tại `frontend/`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: Không phụ thuộc — bắt đầu ngay.
- **Phase 2 (Foundational)**: Phụ thuộc Phase 1 — **CHẶN** toàn bộ Phase 3–7.
- **Phase 3 (US1 — P1)**, **Phase 4 (US2 — P1)**, **Phase 5 (US3 — P2)**, **Phase 6 (US4 — P2)**: Đều phụ thuộc Phase 2. Trong đó:
  - US1 & US2 là ưu tiên P1 (US1 thiết lập DTO/read model & downstream consumers, US2 thiết lập các strategy đơn phép).
  - US3 (Check-in/out) sử dụng `get_active_meeting_requests` từ Phase 2 và đồng bộ tốt với US2.
  - US4 (Admin override, Batch check-in & Job 23:59) dùng `format_user_time_with_offset` từ Phase 1 và `AttendancePolicy` từ Phase 2.
  - **T040 (Backend Gate)** là điểm chốt bắt buộc hoàn tất 100% trước khi chuyển sang Phase 7 (Frontend).
- **Phase 7 (US5 — P3 Frontend)**: Phụ thuộc T040 (Backend hoàn thiện để sinh OpenAPI chính xác ở T041).
- **Phase 8 (Polish)**: Phụ thuộc Phase 7 hoàn tất.

### Parallel Opportunities

- **Phase 2**: T006, T010, T011 có thể làm song song sau khi T003–T005 xong.
- **Phase 3 (US1)**: T012, T013, T015, T016, T017 đều tác động các file tách biệt, chạy song song được; T018 và T019 chạy song song.
- **Phase 4 (US2)**: T020 (`AbsenceStrategy`), T021 (`LateStrategy`), T022 (`ChangeMeetingStrategy`) chạy song song hoàn toàn; T025 và T026 chạy song song.
- **Phase 5 (US3)**: T027 (`CheckInUseCase`), T028 (`CheckInWithCardUseCase`), T029 (`CheckOutUseCase`) chạy song song; T031 và T032 chạy song song.
- **Phase 6 (US4)**: T033 (`UpdateParticipantStatusUseCase`) và T034 (`BatchCheckInParticipantsUseCase`) chạy song song; T038 và T039 chạy song song.
- **Phase 7 (US5)**: Sau khi T041–T042 xong, toàn bộ các UI component T043–T049 có thể triển khai song song.

---

## Parallel Example: User Story 2 & User Story 3

```bash
# Chạy song song 3 strategy đơn phép trong User Story 2:
Task T020: "Refactor AbsenceStrategy trong backend/app/permission_request/application/strategies/absence_strategy.py"
Task T021: "Refactor LateStrategy trong backend/app/permission_request/application/strategies/late_strategy.py"
Task T022: "Refactor ChangeMeetingStrategy trong backend/app/permission_request/application/strategies/change_meeting_strategy.py"

# Chạy song song 3 luồng check-in/out trong User Story 3:
Task T027: "Cập nhật CheckInUseCase (FACE) trong backend/app/meeting/application/checkin_use_case.py"
Task T028: "Cập nhật CheckInWithCardUseCase (CARD) trong backend/app/meeting/application/checkin_with_card_use_case.py"
Task T029: "Cập nhật CheckOutUseCase trong backend/app/meeting/application/checkout_use_case.py"
```

---

## Implementation Strategy

### Backend-First, Single-Release Deployment
1. Hoàn thành **Phase 1 + Phase 2** (nền tảng domain SSOT, schema DB `NOT NULL` cho `attendance_status`/`punctuality_status`/`is_manual_override`, migration `048_refactor_meeting_attendance`, repositories).
2. Hoàn thành tuần tự **US1 (MVP Backend) → US2 → US3 → US4** và vượt qua **Checkpoint T040** (`pytest`, `ruff`, `mypy`, `alembic upgrade head`).
3. Hoàn thành **Phase 7 (US5 Frontend)**: sinh OpenAPI types một lần duy nhất (`npm run generate:api`), refactor toàn bộ UI `meeting` và `permission_request`, kiểm tra `npm run build`.
4. Hoàn thành **Phase 8** và phát hành đồng thời cả Backend + Migration + Frontend trong 1 đợt deploy duy nhất.

## Notes

- Không giữ bất kỳ trường, cột hay wrapper tương thích ngược nào cho `ParticipantStatus` / `status` / `client_event_id` cũ (Constitution X).
- Migration `048_refactor_meeting_attendance` có độ dài revision ID là 31 ký tự (≤ 32 ký tự theo Constitution).
- Mọi mốc giờ đều lưu UTC `TIMESTAMPTZ`; lọc ngày job 23:59 & `CapacityMonitor` dùng ngày lịch tổ chức (`Asia/Ho_Chi_Minh`); lý do vi phạm & thông báo cá nhân dùng múi giờ cá nhân thành viên (`user.timezone`) kèm nhãn offset.


---

## Phase 9: Convergence

- [X] T052 CRITICAL: Remove defensive `isinstance(meeting, Meeting)` / `isinstance(participant, MeetingParticipant)` runtime type checks and dual-path `meeting.participants` fallbacks (replacing `meeting: object` with `meeting: Meeting` and ensuring unit test mocks return strict `MeetingParticipant | None` entities) in `backend/app/permission_request/application/strategies/late_strategy.py`, `backend/app/permission_request/application/strategies/change_meeting_strategy.py`, and their unit tests per Constitution XIX (contradicts)
- [X] T053 CRITICAL: Remove banned `getattr(...)` dynamic attribute access on typed events in `backend/app/violation/application/event_handlers.py` (`_handle_meeting_absence`, `_handle_meeting_late`, `_handle_homework_overdue`) and use explicit union type narrowing instead per Constitution XIII (contradicts)
- [X] T054 Remove unused `update_participant_status` direct-ORM bypass method from `backend/app/meeting/infrastructure/repositories/participant_repository.py` so all participant status mutations flow solely through `MeetingParticipant` + `save()` per FR-004 (unrequested)

---

## Phase 10: Convergence

- [X] T055 CRITICAL: Remove banned `hasattr`/`getattr`/`isinstance` dynamic runtime checks on typed collaborators and entities in `backend/app/duty/notification_handler.py` (`_dispatch_to_users`, `_extract_meeting_participant_ids`, `_resolve_gen2_team_name`, `_send_submitted_notification_task`) and update its unit test mocks to match strict `UserRepository` / entity contracts per Constitution XIII & XIX (contradicts)
- [X] T056 CRITICAL: Replace manual repository/service instantiation in `backend/app/shared/infrastructure/notification/background.py` with Dishka-managed request-scope container resolution for background notification tasks, and make `permission_repo: PermissionRequestRepository` in `DutyNotificationHandler` and `duty_repo: DutyRepository` in `UpdateMeetingUseCase` non-optional mandatory dependencies (updating corresponding tests) per Constitution II & XIV (contradicts)
- [X] T057 Split optional `user: UserEntity | None = None` out of `UnifiedNotificationDispatcher.dispatch` and `dispatch_now` into strict `dispatch_for_user(user: UserEntity, payload: NotificationPayload)` and `dispatch_now_for_user(user: UserEntity, payload: NotificationPayload)` methods, updating callers in `backend/app/meeting/application/event_handlers.py` and `backend/app/duty/notification_handler.py` per Constitution X & XIV (contradicts)
- [X] T058 Review and consolidate legacy `client_event_id` alongside `event_id` / `idempotency_key` in `backend/app/meeting/schemas/participant_schemas.py`, `backend/app/meeting/controllers/attendance_controller.py`, `backend/app/meeting/application/checkin_use_case.py`, and `backend/app/meeting/application/checkout_use_case.py` into a single canonical idempotency key (or explicitly document any external device contract exception) per FR-025 & T050 (partial)
