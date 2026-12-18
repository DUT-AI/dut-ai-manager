# Đặc tả Yêu cầu: PHA 4 — Xây lại Tầng Tài nguyên Nghiệp vụ Gốc (`meeting`, `homework`, `duty`)

**Feature Branch**: `081-phase4-core-resources`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "hãy tiếp tục PHA 4: Xây lại Tầng Tài nguyên Nghiệp vụ Gốc"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Quản lý Buổi sinh hoạt, Ghế ngồi Tự trị & Điểm danh/Đánh giá (`meeting`) (Priority: P1)

Quản trị viên, Mentor và Học viên có thể tạo, cập nhật lịch buổi sinh hoạt, xem danh sách buổi sinh hoạt kèm số ghế trống, điểm danh bằng thẻ ESP32/QR (hỗ trợ chống trùng lặp khi mạng chập chờn), theo dõi điểm danh thời gian thực và thực hiện đánh giá sau buổi sinh hoạt trên nền kiến trúc bất đồng bộ mới.

**Why this priority**: `meeting` là tài nguyên gốc quan trọng nhất ở Tier 4, tự quản lý toàn bộ vòng đời ghế ngồi (`ENROLLED`, `EXCUSED_ABSENT`, v.v.) và cung cấp cổng giao tiếp (`MeetingEnrollmentPort`, `MeetingQueryPort`) cho `duty` (Tier 5) và `permission_request` (Pha 5).

**Independent Test**: Có thể kiểm thử độc lập bằng cách tạo buổi sinh hoạt có giới hạn sức chứa, thêm/chuyển/hủy/đánh dấu vắng có phép học viên qua cổng công khai, kiểm tra số ghế trống được tính toán hoàn toàn nội bộ, điểm danh 2 lần cùng khóa lũy đẳng không sinh bản ghi trùng, và kiểm chứng sự kiện tích hợp trong Outbox.

**Acceptance Scenarios**:

1. **Given** một buổi sinh hoạt có giới hạn sức chứa (`max_seats`), **When** học viên được ghi danh, chuyển ca hoặc hủy ghi danh qua cổng `MeetingEnrollmentPort`, **Then** trạng thái tham gia và số ghế trống cập nhật nhất quán dưới khóa đồng thời, chặn ghi danh nếu hết chỗ.
2. **Given** truy vấn danh sách buổi sinh hoạt hoặc buổi sắp tới còn chỗ trống, **When** người dùng gọi API xem danh sách hoặc cổng truy vấn, **Then** hệ thống tính toán số ghế trống hoàn toàn từ dữ liệu nội bộ của `meeting`, không phụ thuộc vào phân hệ đơn từ (`permission_request`).
3. **Given** học viên thực hiện quét thẻ ESP32 hoặc điểm danh QR nhiều lần với cùng mã sự kiện lũy đẳng (`idempotency_key`), **When** hệ thống xử lý điểm danh, **Then** chỉ ghi nhận một lần điểm danh hợp lệ, xác định đúng trạng thái đúng giờ/đi trễ và phát sinh sự kiện `ParticipantCheckedInEvent`.
4. **Given** buổi sinh hoạt kết thúc hoặc lịch họp thay đổi, **When** cập nhật lịch hoặc hệ thống kiểm tra cuối ngày phát hiện vắng không phép, đi trễ không phép hoặc quá hạn đánh giá, **Then** các sự kiện tích hợp tương ứng được ghi nguyên tử vào Outbox.

---

### User Story 2 - Quản lý Bài tập, Nộp bài & Chấm điểm (`homework`) (Priority: P1)

Mentor và Học viên có thể giao bài tập cho cá nhân/nhóm, theo dõi trạng thái nộp bài (coding/game), nộp bài, chấm điểm/nhận xét, gia hạn hoặc khôi phục hạn nộp cho từng học viên, và đồng bộ dữ liệu bài tập từ hệ thống ngoài bất đồng bộ qua Worker.

**Why this priority**: `homework` là tài nguyên gốc song hành với `meeting` ở Tier 4, làm chủ chân lý duy nhất (SSOT) về đánh giá hoàn thành bài tập và cung cấp `HomeworkDeadlinePort` / `HomeworkQueryPort` cho Pha 5.

**Independent Test**: Có thể kiểm thử độc lập bằng cách tạo bài tập với hạn nộp theo từng người được giao, nộp bài và đánh giá trạng thái hoàn thành qua Aggregate Root, chấm điểm phát sinh `HomeworkGradedEvent`, và gia hạn/khôi phục hạn nộp qua `HomeworkDeadlinePort`.

**Acceptance Scenarios**:

1. **Given** bài tập được tạo và giao cho danh sách học viên/nhóm, **When** lưu bài tập, **Then** hệ thống khởi tạo hạn nộp riêng cho từng học viên và ghi `HomeworkAssignedEvent` vào Outbox.
2. **Given** học viên nộp bài hoặc cần đánh giá trạng thái chưa nộp, **When** hệ thống đánh giá bài nộp hoặc truy vấn danh sách chưa hoàn thành, **Then** toàn bộ logic đánh giá đi qua nguồn chân lý duy nhất của `Homework` (không rẽ nhánh fallback) và trả về Read DTO không chứa giá trị null sai hợp đồng.
3. **Given** phân hệ đơn từ (hoặc cổng quản trị) yêu cầu gia hạn hoặc khôi phục hạn nộp cho một học viên, **When** gọi `HomeworkDeadlinePort`, **Then** hạn nộp của riêng học viên đó được cập nhật nguyên tử mà không làm thay đổi hạn gốc của học viên khác.
4. **Given** yêu cầu đồng bộ kết quả bài tập/quiz từ hệ thống ngoài hoặc quét quá hạn nộp bài, **When** kích hoạt xử lý, **Then** tác vụ chạy bất đồng bộ qua Worker/Outbox mà không làm nghẽn luồng API chính.

---

### User Story 3 - Quản lý Lịch trực nhật Phòng Lab (`duty`) (Priority: P2)

Quản trị viên và Thành viên có thể tạo, cập nhật, xóa lịch trực nhật, nộp minh chứng trực nhật, duyệt/hoàn tất ca trực, và tự động nhận thông báo hoặc điều chỉnh nhắc trực nhật khi có học viên mới ghi danh hoặc lịch buổi sinh hoạt thay đổi.

**Why this priority**: `duty` ở Tier 5 phụ thuộc vào `user`, `team`, và `meeting`; hoàn thành `duty` sau `meeting` giúp giải phóng hoàn toàn trách nhiệm nhắc trực nhật khỏi `permission_request` trước khi bước vào Pha 5.

**Independent Test**: Có thể kiểm thử độc lập bằng cách tạo lịch trực gắn với buổi sinh hoạt, nộp minh chứng, duyệt hoàn tất, và mô phỏng sự kiện `TraineeEnrolledInMeetingEvent` / `MeetingScheduleUpdatedEvent` qua Worker để xác minh phản ứng tự động của `duty`.

**Acceptance Scenarios**:

1. **Given** quản trị viên tạo hoặc cập nhật lịch trực nhật gắn với nhóm/thành viên và buổi sinh hoạt (nếu có), **When** lưu lịch trực, **Then** dữ liệu được lưu nguyên tử kèm `DutyScheduledEvent` trong Outbox.
2. **Given** thành viên nộp minh chứng hoàn thành trực nhật, **When** gửi minh chứng, **Then** trạng thái ca trực cập nhật và phát sinh `DutyEvidenceSubmittedEvent` vào Outbox.
3. **Given** có sự kiện `TraineeEnrolledInMeetingEvent` hoặc `MeetingScheduleUpdatedEvent` từ `meeting`, **When** Worker xử lý sự kiện Outbox, **Then** phân hệ `duty` tự động đối chiếu lịch trực của buổi sinh hoạt liên quan và gửi thông báo nhắc trực nhật phù hợp.
4. **Given** ca trực quá hạn mà chưa hoàn thành minh chứng, **When** tác vụ kiểm tra quá hạn trên Worker chạy, **Then** hệ thống phát sinh `DutyOverdueDetectedEvent` vào Outbox.

---

### Edge Cases

- Hai yêu cầu ghi danh/chuyển ca vào cùng một buổi sinh hoạt có `max_seats` chỉ còn 1 chỗ gửi đến đồng thời: Hệ thống dùng khóa đồng thời/lạc quan để chỉ cho phép 1 yêu cầu thành công, yêu cầu còn lại nhận lỗi vượt sức chứa (`CapacityExceededError`) chứ không âm ghế.
- Học viên chuyển ca từ buổi A sang buổi B nhưng buổi B đã đầy: Toàn bộ giao dịch hoàn tác (rollback), học viên vẫn giữ nguyên vị trí ở buổi A.
- Điểm danh bằng thẻ/QR lặp lại nhiều lần hoặc sau khi buổi sinh hoạt đã kết thúc / người dùng không thuộc danh sách tham gia (khi không mở tự do): Xử lý lũy đẳng với request trùng khóa và báo lỗi miền rõ ràng (`BusinessRuleViolationError` / `EntityNotFoundError`) cho trường hợp không hợp lệ.
- Truy cập thông tin người dùng hoặc nhóm trong `meeting`, `homework`, `duty`: Chỉ lấy thông tin tóm tắt/liên hệ thông qua `UserQueryPort` và `TeamQueryPort` của Pha 3; từ chối thao tác nếu user hoặc team không tồn tại/ngưng hoạt động.
- Worker xử lý sự kiện `TraineeEnrolledInMeetingEvent` hoặc `MeetingScheduleUpdatedEvent` bị gửi lại (at-least-once delivery): Bộ xử lý của `duty` đảm bảo lũy đẳng, không gửi trùng lặp thông báo hoặc làm sai lệch dữ liệu.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI di cư hoàn toàn 3 phân hệ `meeting`, `homework`, và `duty` sang kiến trúc Full Async + CQRS (`commands/` dùng `AsyncUnitOfWork` + `DomainError`, `queries/` dùng Pure Async SQL Projection sang frozen DTOs), xóa bỏ toàn bộ phiên bản đồng bộ và các file `use_cases.py` gom cục cũ.
- **FR-002**: Phân hệ `meeting` PHẢI tự quản lý toàn bộ vòng đời người tham gia và tính toán sức chứa/ghế trống 100% nội bộ, không import hoặc truy vấn vào `permission_request`.
- **FR-003**: Phân hệ `meeting` PHẢI hiện thực hóa đầy đủ `MeetingQueryPort` và `MeetingEnrollmentPort` trong `app/meeting/contracts.py`, hỗ trợ kiểm soát sức chứa an toàn đồng thời (concurrency-safe) và phát sinh đầy đủ các sự kiện tích hợp đã khóa (`MeetingCreatedEvent`, `MeetingScheduleUpdatedEvent`, `TraineeEnrolledInMeetingEvent`, `TraineeTransferredMeetingEvent`, `ParticipantCheckedInEvent`, `ParticipantUnexcusedAbsenceDetectedEvent`, `ParticipantUnexcusedLateDetectedEvent`, `MeetingEvaluationOverdueDetectedEvent`).
- **FR-004**: Phân hệ `homework` PHẢI hiện thực hóa đầy đủ `HomeworkQueryPort` và `HomeworkDeadlinePort` trong `app/homework/contracts.py`, giữ vững nguồn chân lý duy nhất (SSOT) trên Aggregate Root `Homework`, không dùng logic fallback hai đường, và phát sinh các sự kiện tích hợp (`HomeworkAssignedEvent`, `HomeworkGradedEvent`, `HomeworkOverdueDetectedEvent`).
- **FR-005**: Phân hệ `duty` PHẢI hiện thực hóa `DutyQueryPort` trong `app/duty/contracts.py`, đăng ký các Outbox Consumer trên Worker lắng nghe `TraineeEnrolledInMeetingEvent` và `MeetingScheduleUpdatedEvent`, và phát sinh các sự kiện (`DutyScheduledEvent`, `DutyEvidenceSubmittedEvent`, `DutyOverdueDetectedEvent`).
- **FR-006**: Không phân hệ nào trong `meeting`, `homework`, `duty` được phép import chéo vào tầng `domain/`, `application/` hoặc `infrastructure/` của phân hệ khác; mọi giao tiếp liên phân hệ PHẢI đi qua `contracts.py` theo đúng DAG (`user`/`team` $\rightarrow$ `meeting`/`homework` $\rightarrow$ `duty`) và vượt qua `tach check`.
- **FR-007**: Các tác vụ định kỳ/quét quá hạn của 3 phân hệ (kiểm tra điểm danh cuối ngày, quá hạn đánh giá buổi họp, quá hạn nộp bài tập, quá hạn trực nhật, đồng bộ bài tập ngoài) PHẢI chạy trên tiến trình Worker (`WorkerCronCoordinator` / Outbox) thay vì nhúng trong tiến trình Web Gateway.
- **FR-008**: Cả 3 phân hệ PHẢI được đăng ký Dishka providers, gắn lại router lên `app/main.py`, đăng ký Outbox/Cron handlers lên `app/worker/main.py`, và khóa cứng trong `strict_enforced_paths` của `backend/tach.toml`.

### Key Entities

- **Meeting & MeetingParticipant (`meeting`)**: Thực thể buổi sinh hoạt (tiêu đề, thời gian bắt đầu/kết thúc, sức chứa tối đa, cấu hình điểm danh, đánh giá) và thành viên tham gia (vai trò, trạng thái điểm danh, trạng thái đúng giờ, cờ vắng có phép, mốc đi trễ có phép).
- **Homework & HomeworkAssignee & HomeworkSubmission (`homework`)**: Thực thể bài tập (tiêu đề, hạn mặc định, cấu hình bài tập coding/game) gắn với từng học viên được giao (hạn riêng từng người) và bài nộp/chấm điểm.
- **DutySchedule (`duty`)**: Thực thể lịch trực nhật phòng Lab (ngày trực, buổi sinh hoạt liên kết nếu có, danh sách nhóm/người phụ trách, trạng thái, minh chứng hoàn thành).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% các luồng API của `meeting`, `homework`, và `duty` (tạo/sửa/xóa, điểm danh ESP32/QR idempotent, SSE, đánh giá, giao/nộp/chấm/gia hạn bài tập, quản lý và nộp minh chứng trực nhật) hoạt động ổn định và vượt qua toàn bộ bộ kiểm thử tích hợp + kiểm thử đồng thời (concurrency tests) trên PostgreSQL thật.
- **SC-002**: Công cụ kiểm tra kiến trúc (`tach check`), kiểm tra tĩnh (`ruff`, `ty`), và bộ kiểm thử kiến trúc đạt 100% xanh cho cả 3 phân hệ (0 import chéo ngoài `contracts.py`, 0 rò rỉ framework vào `domain`/`application`).
- **SC-003**: Tác vụ cập nhật ghế trống khi nhiều người cùng ghi danh/chuyển ca đồng thời vào 1 buổi sinh hoạt không bao giờ vượt quá `max_seats` (0 sai lệch sức chứa trong kiểm thử race-condition).
- **SC-004**: Luồng Outbox từ `meeting` (`TraineeEnrolledInMeetingEvent`, `MeetingScheduleUpdatedEvent`) được Worker xử lý thành công tới consumer của `duty` với tính lũy đẳng 100%.

## Assumptions

- Tầng lõi Pha 2 (`AsyncUnitOfWork`, `Outbox`, `Worker`, `AuthPrincipal`, `DomainError`) và tầng đáy Pha 3 (`user`, `rbac`, `team`, `auth`) đã hoàn tất và ổn định.
- Lược đồ cơ sở dữ liệu đã ở phiên bản sau Pha 1 (`053_violation_bonus_ledgers`, bao gồm các cột self-contained roster của `meeting`).
- Các phân hệ Pha 5–6 (`permission_request`, `violation`, `bonus_point`, `zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`) chưa được bật lại ở Pha 4; các sự kiện quá hạn/vi phạm do Pha 4 phát ra sẽ được lưu chuẩn xác vào `outbox_events` để Pha 5–6 tiêu thụ khi chúng được kết nối.
