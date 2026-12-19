# Đặc tả Yêu cầu: Tách Dedicated Worker dùng Framework `arq` ra Thư mục Độc lập (`worker/`) kèm `Dockerfile` riêng

**Feature Branch**: `085-arq-standalone-worker`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "Tôi muốn tách worker bằng 1 framework arq bằng 1 folder cùng cấp với backend và có dockerfile riêng"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Vận hành Tiến trình Worker Độc lập trên `arq` tại Thư mục `worker/` (Priority: P1)

Đội ngũ vận hành có thể khởi chạy, scale ngang và triển khai tiến trình xử lý nền tại thư mục độc lập `worker/` (cùng cấp với `backend/` và `frontend/`), sử dụng framework `arq` trên Redis và đóng gói bằng `worker/Dockerfile` riêng biệt trong `docker-compose.yml`.

**Why this priority**: Mục tiêu cốt lõi của yêu cầu là tách biệt hoàn toàn runtime, dependency, và container build của tiến trình Worker khỏi Web API (`backend/`) để scale độc lập và vận hành trên nền framework chuẩn `arq`.

**Independent Test**: Có thể kiểm thử độc lập bằng cách build Docker image từ `worker/Dockerfile`, khởi chạy `arq` worker kết nối PostgreSQL + Redis, và kiểm chứng khởi động/tắt êm (graceful shutdown) sạch sẽ không cần chạy FastAPI web server.

**Acceptance Scenarios**:

1. **Given** dự án có thư mục `worker/` cùng cấp với `backend/` kèm `worker/Dockerfile` và service `worker` trong `docker-compose.yml`, **When** build và chạy container `worker`, **Then** tiến trình `arq` khởi động thành công, kết nối PostgreSQL + Redis, và vượt qua healthcheck.
2. **Given** tiến trình `worker` nhận tín hiệu dừng (`SIGTERM`/`SIGINT`), **When** đang xử lý tác vụ, **Then** `arq` hoàn tất tác vụ đang chạy dở trong thời gian cho phép, giải phóng khóa Leader (nếu đang giữ) và đóng kết nối DB/Redis gọn gàng.

---

### User Story 2 - Xử lý Sự kiện Outbox & Tác vụ Nền qua `arq` (Priority: P1)

Mọi sự kiện tích hợp được ghi vào bảng `outbox_events` từ 16 phân hệ của `backend/` (cấp tài khoản/role, thông báo, đồng bộ lịch trực nhật, ghi nhận vi phạm tự động, hóa đơn) đều được tiến trình `worker/` xử lý tin cậy, có retry exponential backoff, hỗ trợ `DEAD_LETTER` và phát lại (Replay).

**Why this priority**: Toàn bộ luồng nghiệp vụ bất đồng bộ của 16 phân hệ hiện phụ thuộc vào cơ chế xử lý Outbox; tách Worker sang `arq` không được làm mất bất kỳ sự kiện hay tính lũy đẳng nào.

**Independent Test**: Có thể kiểm thử độc lập bằng cách ghi sự kiện vào `outbox_events` trên PostgreSQL thật, chạy tác vụ xử lý trên `arq` worker và xác minh trạng thái chuyển `COMPLETED`, retry khi lỗi, và Replay được khi ở `DEAD_LETTER`.

**Acceptance Scenarios**:

1. **Given** `backend/` ghi sự kiện vào `outbox_events` trong cùng giao dịch nghiệp vụ, **When** `worker/` chạy chu kỳ xử lý Outbox, **Then** toàn bộ các handler đã đăng ký (Pha 3–6) được thực thi lũy đẳng, hỗ trợ nhiều bản sao Worker chạy song song mà không xử lý trùng sự kiện.
2. **Given** một sự kiện gặp lỗi tạm thời (như mất kết nối Discord/SMTP), **When** `worker/` xử lý, **Then** sự kiện được thử lại theo backoff và chuyển `DEAD_LETTER` nếu vượt quá số lần thử tối đa; quản trị viên có thể chạy lệnh Replay trong `worker/` để phát lại.

---

### User Story 3 - Chạy Tác vụ Định kỳ (Cron Jobs) trên `arq` chỉ tại 1 Leader Worker (Priority: P1)

Tất cả 6 tác vụ định kỳ của hệ thống (kiểm tra điểm danh cuối ngày, quá hạn đánh giá buổi họp, quá hạn nộp bài tập, quá hạn trực nhật, quét nhắc nhở, dọn dẹp thông báo cũ) được khai báo và điều phối bằng `arq.cron`, đảm bảo khi scale nhiều bản sao `worker` cho tác vụ thường thì chỉ duy nhất 1 worker thực thi mỗi chu kỳ cron.

**Why this priority**: Ngăn tuyệt đối hiện tượng chạy trùng cron gây gửi spam thông báo hoặc tăng tải thừa khi chạy nhiều replica `worker`.

**Independent Test**: Có thể kiểm thử độc lập bằng cách chạy 2 instance cron song song với cùng Redis và xác nhận chỉ 1 instance thực thi tác vụ định kỳ trong mỗi chu kỳ.

**Acceptance Scenarios**:

1. **Given** 6 tác vụ định kỳ được đăng ký trong cấu hình `arq`, **When** đến lịch chạy cron, **Then** mỗi tác vụ chạy trên `AsyncContainer` độc lập của Worker và chỉ 1 instance giữ khóa Redis thực thi thành công.
2. **Given** replica đang giữ khóa cron bị dừng đột ngột, **When** đến chu kỳ kế tiếp, **Then** replica còn lại tự động tiếp quản thực thi cron mà không cần can thiệp thủ công.

---

### Edge Cases

- Code nghiệp vụ trong `backend/` thay đổi (thêm/sửa handler hoặc contract): Cơ chế đóng gói `worker/` phải đảm bảo đồng bộ nhất quán, không phát sinh tình trạng chạy code cũ bị lệch schema hoặc lệch logic giữa `backend/` và `worker/`.
- Kết nối Redis bị gián đoạn tạm thời: `arq` tự động kết nối lại theo cấu hình retry, không làm mất dữ liệu sự kiện vì chân lý nguồn vẫn nằm bền vững trong bảng `outbox_events` trên PostgreSQL.
- Xóa/di chuyển `backend/app/worker/` cũ sau khi tách sang `worker/`: Phải cập nhật lại toàn bộ kiểm thử tích hợp Pha 2–7 để không gãy bộ test hồi quy 159 tests hiện có.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI tổ chức tiến trình Worker tại thư mục riêng `worker/` nằm cùng cấp với `backend/` và `frontend/`, có cấu hình dependency (`worker/pyproject.toml`), entrypoint `arq` (`WorkerSettings`), và `worker/Dockerfile` riêng biệt.
- **FR-002**: `worker/` PHẢI tái sử dụng 100% mã nguồn nghiệp vụ, Dishka providers và handlers của `backend/` thông qua Monorepo Docker build context `.` (cài đặt `backend` làm local package bên trong `worker/Dockerfile`), tuyệt đối không sao chép trùng lặp logic nghiệp vụ.
- **FR-003**: `worker/` PHẢI vận hành trên framework `arq` theo mô hình 3 luồng rõ ràng:
  1. **Direct Redis Jobs (`functions`)**: Tiếp nhận và xử lý các tác vụ nền bất đồng bộ do `backend/` chủ động đẩy qua Redis (`enqueue_job`, thông qua cổng `JobQueuePort` được đăng ký trong Dishka của `backend/`).
  2. **Transactional Outbox (`on_startup` / `on_shutdown`)**: Khởi chạy `OutboxRelayRunner` song song trong vòng đời `arq` đọc trực tiếp từ PostgreSQL `outbox_events` (`FOR UPDATE SKIP LOCKED`), giữ PostgreSQL là nguồn chân lý duy nhất về trạng thái, retry backoff và `DEAD_LETTER` (không chồng chéo 2 tầng retry).
  3. **Scheduled Cron Jobs (`cron_jobs`)**: Chạy 6 tác vụ định kỳ qua `arq.cron` kết hợp khóa Leader Redis (chỉ 1 Worker thực thi mỗi chu kỳ khi scale nhiều replicas).
- **FR-004**: Toàn bộ 6 tác vụ định kỳ (`meeting_attendance_end_of_day`, `meeting_evaluation_overdue`, `homework_overdue_scan`, `duty_overdue_scan`, `reminder_scan_and_send`, `reminder_housekeeping`) PHẢI chạy qua `arq.cron` kết hợp cơ chế khóa đơn (single-leader / single-execution lock trên Redis) để đảm bảo chỉ 1 worker thực thi cron khi scale nhiều replicas.
- **FR-005**: Hệ thống PHẢI bổ sung service `worker` vào `docker-compose.yml` (sử dụng `worker/Dockerfile`, phụ thuộc `postgres` và `redis` healthy, cấu hình healthcheck riêng) và giữ nguyên công cụ CLI phát lại sự kiện `DEAD_LETTER` (Replay).
- **FR-006**: Toàn bộ mã nguồn mới trong `worker/` PHẢI tuân thủ Hiến pháp v2.0.0 (`100% Native Async`, Dishka DI, `0` `# noqa`, `0` `hasattr`/`getattr`, `0` `# type: ignore`, UTC `DTZ`, `ruff` và `ty` 0 lỗi) và bảo toàn 100% bộ kiểm thử hồi quy hiện có.

### Key Entities

- **`worker/` Package & `WorkerSettings` (`arq`)**: Điểm khởi chạy `arq` quản lý vòng đời `AsyncContainer`, danh sách tác vụ (`functions`), lịch định kỳ (`cron_jobs`), và kết nối Redis/PostgreSQL.
- **Docker Service `worker`**: Container độc lập được build từ `worker/Dockerfile` và điều phối cùng `backend`, `postgres`, `redis` trong `docker-compose.yml`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: `worker/Dockerfile` build thành công và service `worker` khởi chạy ổn định trong `docker-compose.yml`, xử lý được sự kiện Outbox và 6 cron jobs qua `arq` mà không cần chạy tiến trình FastAPI Web.
- **SC-002**: 100% sự kiện Outbox (Pha 3–6) và 6 tác vụ cron định kỳ hoạt động chính xác, lũy đẳng, hỗ trợ scale nhiều worker replicas mà không xử lý trùng sự kiện hay chạy trùng cron.
- **SC-003**: Toàn bộ kiểm tra tĩnh (`ruff`, `ty`, `0` `# noqa`/`hasattr`/`getattr`) và toàn bộ bộ kiểm thử tích hợp Pha 1–7 + bộ kiểm thử mới cho `arq` worker đạt `100% PASSED` (`0 failed, 0 skipped`).

## Assumptions

- `redis:7-alpine` đã có sẵn trong `docker-compose.yml` và là broker/backend trực tiếp cho `arq`.
- Thư mục `backend/app/worker/` cũ sẽ được thay thế hoặc rút gọn hoàn toàn sau khi di chuyển sang `worker/` (tránh tồn tại 2 worker song song trái Hiến pháp X).
