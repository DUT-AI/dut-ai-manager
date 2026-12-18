# Đặc tả Yêu cầu: PHA 5 — Xây lại Tầng Quy trình Đơn từ & Sổ cái Điểm / Vi phạm (`permission_request` $\rightarrow$ `violation` & `bonus_point`)

**Feature Branch**: `082-phase5-permissions-and-ledgers`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "Bắt đầu Pha 5: Xây lại Tầng Quy trình Đơn từ & Sổ cái Điểm / Vi phạm (permission_request -> violation & bonus_point)"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Quy trình Đơn xin phép theo Máy trạng thái (`permission_request`) (Priority: P1)

Thành viên có thể gửi đơn xin phép (`ABSENCE`, `LATE`, `POSTPONE`, `CHANGE_MEETING`, `JOIN_MEETING`, `OTHER`) và hủy đơn hợp lệ; Quản trị viên có thể duyệt hoặc từ chối các đơn cần xét duyệt thủ công. Mọi chuyển đổi trạng thái tuân theo máy trạng thái tường minh (`SUBMITTED -> APPROVED | REJECTED -> CANCELLED`) và tự động đồng bộ sang buổi sinh hoạt hoặc hạn nộp bài tập thông qua cổng công khai của Pha 4.

**Why this priority**: `permission_request` nằm ở Tier 6 — ngay dưới `violation` (Tier 7) và quyết định các trạng thái miễn trừ (`vắng có phép`, `đi trễ có phép`, `đổi/tham gia buổi họp`, `gia hạn bài tập`). Hoàn thiện phân hệ này giúp xóa bỏ hoàn toàn việc giữ 7 repository ngoại lai.

**Independent Test**: Có thể kiểm thử độc lập bằng cách gửi từng loại đơn (tự động duyệt vs duyệt thủ công), kiểm tra trạng thái buổi sinh hoạt/hạn nộp bài tập được cập nhật qua `MeetingEnrollmentPort`/`HomeworkDeadlinePort`, từ chối nếu buổi đích hết chỗ, và hủy đơn đã duyệt để xác minh hoàn tác trạng thái.

**Acceptance Scenarios**:

1. **Given** học viên gửi đơn `ABSENCE`, `LATE`, `POSTPONE`, `CHANGE_MEETING`, hoặc `JOIN_MEETING` hợp lệ (ví dụ buổi đích còn chỗ trống), **When** xử lý tạo đơn, **Then** chính sách `AutoApprovalPolicy` chuyển đơn sang `APPROVED`, đồng bộ ngay trạng thái tương ứng qua `MeetingEnrollmentPort` hoặc `HomeworkDeadlinePort`, và ghi `PermissionRequestApprovedEvent` vào Outbox.
2. **Given** học viên gửi đơn `JOIN_MEETING` hoặc `CHANGE_MEETING` khi buổi sinh hoạt đích đã hết chỗ, **When** thực thi ghi danh/chuyển ca qua cổng `meeting`, **Then** toàn bộ giao dịch bị từ chối và hoàn tác, không tạo đơn `APPROVED` sai lệch.
3. **Given** học viên gửi đơn loại `OTHER`, **When** lưu đơn, **Then** đơn ở trạng thái `SUBMITTED` và ghi `PermissionRequestSubmittedEvent`; Quản trị viên có thể gọi hành động duyệt (`APPROVED`) hoặc từ chối (`REJECTED`) tường minh.
4. **Given** đơn đang ở trạng thái `SUBMITTED` hoặc `APPROVED`, **When** người tạo (hoặc Quản trị viên) thực hiện hủy đơn (`CANCELLED`), **Then** hệ thống chuyển trạng thái sang `CANCELLED`, hoàn tác các thay đổi trước đó trên buổi họp/hạn bài tập (nếu đã duyệt), và ghi `PermissionRequestCancelledEvent` vào Outbox.

---

### User Story 2 - Sổ cái Vi phạm Bất biến (`violation`) (Priority: P1)

Hệ thống tự động ghi nhận vi phạm từ các sự kiện quá hạn/vắng/trễ do Worker phát hiện hoặc do Quản trị viên tạo thủ công dưới dạng bút toán `CHARGE (+1)` bất biến; khi Quản trị viên gỡ phạt (waive) một vi phạm, hệ thống ghi kèm bút toán đối ứng `WAIVER (-1)` và cập nhật nguyên tử thống kê tháng (`monthly_stats`) mà không sửa hay xóa dòng lịch sử gốc.

**Why this priority**: `violation` là nguồn dữ liệu đầu vào trực tiếp cho tính tiền phạt/đối soát (`billing` ở Pha 6) và báo cáo minh bạch (`report`), đòi hỏi nhật ký bất biến truy vết 100% và không bao giờ lệch thống kê tháng.

**Independent Test**: Có thể kiểm thử độc lập bằng cách phát sinh sự kiện vi phạm từ Outbox Worker và tạo thủ công, kiểm tra số dư vi phạm và `monthly_stats`, sau đó thực hiện gỡ phạt (`WAIVER`) và xác minh bút toán gốc vẫn nguyên vẹn trong khi số dư hiệu lực giảm đúng 1.

**Acceptance Scenarios**:

1. **Given** Outbox Worker nhận sự kiện `ParticipantUnexcusedAbsenceDetectedEvent`, `ParticipantUnexcusedLateDetectedEvent`, `MeetingEvaluationOverdueDetectedEvent`, `HomeworkOverdueDetectedEvent`, hoặc `DutyOverdueDetectedEvent`, **When** bộ xử lý của `violation` chạy lũy đẳng, **Then** kiểm tra điều kiện miễn trừ hợp lệ (nếu chưa có đơn duyệt hợp lệ) và ghi bút toán `CHARGE (+1)` vào sổ cái, đồng thời tăng bộ đếm tháng tương ứng và ghi `ViolationChargedEvent`.
2. **Given** Quản trị viên tạo vi phạm thủ công hoặc thực hiện gỡ phạt (`waive`) một bút toán `CHARGE` đang hiệu lực, **When** giao dịch hoàn tất, **Then** hệ thống ghi thêm bút toán đối ứng `WAIVER (-1)` tham chiếu `reference_entry_id`, cập nhật nguyên tử `monthly_stats`, và ghi `ViolationWaivedEvent` (không xóa hoặc ghi đè dòng `CHARGE` gốc).
3. **Given** một bút toán `CHARGE` đã được `WAIVER` trước đó, **When** có yêu cầu gỡ phạt lại lần nữa, **Then** hệ thống từ chối thao tác trùng lặp với lỗi miền rõ ràng, ngăn số dư vi phạm bị âm.
4. **Given** phân hệ thanh toán hoặc thành viên cần xem số dư vi phạm, danh sách bút toán chưa lập hóa đơn hoặc lịch sử sổ cái, **When** truy vấn qua `ViolationQueryPort` hoặc API, **Then** hệ thống trả về số liệu tổng hợp chính xác (`total_charges`, `total_waivers`, `active_violation_count`).

---

### User Story 3 - Sổ cái Điểm thưởng Bất biến (`bonus_point`) (Priority: P2)

Quản trị viên (hoặc sự kiện hoạt động hợp lệ) có thể cộng điểm thưởng cho thành viên bằng bút toán `AWARD (+points)` bất biến; khi cần thu hồi/hủy điểm thưởng do sai sót, Quản trị viên thực hiện hoàn tác bằng bút toán `REVERSAL (-points)` tham chiếu bút toán gốc và đồng bộ nguyên tử bảng `monthly_stats`.

**Why this priority**: `bonus_point` vận hành song song với `violation` ở Tier 7 theo cùng mô hình Sổ cái bất biến độc lập, đảm bảo tính minh bạch điểm hoạt động của thành viên.

**Independent Test**: Có thể kiểm thử độc lập bằng cách cộng điểm thưởng (`AWARD`), kiểm tra điểm ròng (`net_points`) và `monthly_stats`, thực hiện hoàn tác (`REVERSAL`), và kiểm tra từ chối hoàn tác lần 2 trên cùng bút toán gốc.

**Acceptance Scenarios**:

1. **Given** Quản trị viên (hoặc bộ xử lý sự kiện hoạt động) cộng điểm thưởng hợp lệ (`points > 0`), **When** lưu giao dịch, **Then** hệ thống ghi bút toán `AWARD` vào sổ cái điểm thưởng, cộng dồn vào `monthly_stats`, và ghi `BonusPointAwardedEvent` vào Outbox.
2. **Given** một bút toán `AWARD` đang hiệu lực cần hủy bỏ, **When** Quản trị viên thực hiện hành động hoàn tác (`reverse`), **Then** hệ thống ghi bút toán `REVERSAL (-points)` trỏ về `reference_entry_id`, trừ điểm tương ứng trong `monthly_stats`, và ghi `BonusPointReversedEvent` (giữ nguyên bút toán gốc).
3. **Given** một bút toán `AWARD` đã được `REVERSAL` trước đó hoặc yêu cầu hoàn tác chính bút toán `REVERSAL`, **When** gọi hoàn tác, **Then** hệ thống từ chối với lỗi miền rõ ràng.

---

### Edge Cases

- Hủy đơn `PERMISSION_REQUEST` khi trạng thái hiện tại là `REJECTED` hoặc `CANCELLED`: Máy trạng thái từ chối chuyển đổi không hợp lệ (`InvalidStateTransitionError`).
- Hai yêu cầu gỡ phạt (`waive`) cùng một `CHARGE` hoặc hai yêu cầu hoàn tác (`reverse`) cùng một `AWARD` gửi đồng thời: Hệ thống khóa/kiểm tra duy nhất ở mức giao dịch để chỉ cho phép tối đa 1 bút toán đối ứng cho mỗi bút toán gốc.
- Outbox Worker giao lại (retry/duplicate delivery) cùng một sự kiện `HomeworkOverdueDetectedEvent` hoặc `ParticipantUnexcusedAbsenceDetectedEvent`: Bộ xử lý của `violation` kiểm tra khóa nguồn (`source_type`, `source_id`, `user_id`) để đảm bảo lũy đẳng, tuyệt đối không phạt 2 lần cho cùng 1 lỗi.
- Truy vấn hoặc thao tác xóa cứng/sửa trực tiếp lịch sử sổ cái: API v2 thay thế các endpoint `DELETE`/`PUT` sửa đè cũ bằng các hành động sổ cái chuẩn (`waive`, `reverse`) nhằm bảo vệ tính bất biến của sổ cái.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI di cư hoàn toàn 3 phân hệ `permission_request`, `violation`, và `bonus_point` sang kiến trúc Full Async + CQRS (`commands/` dùng `AsyncUnitOfWork` + `DomainError`, `queries/` dùng Pure Async SQL Projection sang frozen DTOs), xóa bỏ toàn bộ phiên bản đồng bộ và các file `use_cases.py` gom cục cũ.
- **FR-002**: Phân hệ `permission_request` PHẢI hiện thực hóa Aggregate Root `PermissionRequest` với máy trạng thái tường minh (`SUBMITTED -> APPROVED | REJECTED -> CANCELLED`), chiến lược duyệt (`AutoApprovalPolicy`, `ManualApprovalPolicy`), và chỉ giao tiếp với `meeting` / `homework` qua `MeetingEnrollmentPort`, `MeetingQueryPort`, `HomeworkDeadlinePort`, `HomeworkQueryPort` (không giữ repository của module khác).
- **FR-003**: Phân hệ `permission_request` PHẢI hiện thực hóa `PermissionQueryPort` và phát sinh đầy đủ các sự kiện Outbox (`PermissionRequestSubmittedEvent`, `PermissionRequestApprovedEvent`, `PermissionRequestRejectedEvent`, `PermissionRequestCancelledEvent`), đồng thời cung cấp các endpoint API v2 tường minh (`submit`, `approve`, `reject`, `cancel`).
- **FR-004**: Phân hệ `violation` PHẢI vận hành mô hình Sổ cái Bất biến (`CHARGE` / `WAIVER`) độc lập với `bonus_point`, cập nhật nguyên tử `monthly_stats` trong cùng `AsyncUnitOfWork`, chống gỡ phạt trùng lặp trên cùng `CHARGE`, hiện thực hóa `ViolationQueryPort`, và cung cấp các endpoint API v2 tường minh (`create`, `waive`, `bulk-waive`).
- **FR-005**: Phân hệ `bonus_point` PHẢI vận hành mô hình Sổ cái Bất biến (`AWARD` / `REVERSAL`) độc lập với `violation`, cập nhật nguyên tử `monthly_stats` trong cùng `AsyncUnitOfWork`, chống hoàn tác trùng lặp trên cùng `AWARD`, hiện thực hóa `BonusPointQueryPort`, và cung cấp các endpoint API v2 tường minh (`award`, `reverse`).
- **FR-006**: Hệ thống Worker PHẢI đăng ký các Outbox Consumers lũy đẳng cho `violation` (lắng nghe các sự kiện quá hạn/vắng/trễ từ `meeting`, `homework`, `duty`) và thông báo trạng thái đơn từ / biến động sổ cái qua `AsyncNotificationDispatcher`.
- **FR-007**: Không phân hệ nào trong 3 phân hệ được phép import chéo vào nội bộ module khác hoặc dùng `# noqa`, `hasattr`, `getattr`, `# type: ignore`; mọi giao tiếp liên phân hệ tuân thủ DAG (`tach.toml`) và vượt qua `tach check`.
- **FR-008**: Cả 3 phân hệ PHẢI được đăng ký Dishka providers, gắn router lên `app/main.py`, đăng ký Outbox handlers lên `app/worker/main.py`, và khóa cứng trong `strict_enforced_paths` của `backend/tach.toml`.

### Key Entities

- **PermissionRequest (`permission_request`)**: Thực thể đơn xin phép (người gửi, loại đơn, trạng thái máy trạng thái, payload có kiểu mạnh theo từng loại đơn, người duyệt/hủy, lý do/ghi chú).
- **ViolationLedgerEntry (`violation`)**: Bút toán sổ cái vi phạm bất biến (`entry_type`: `CHARGE` | `WAIVER`, `weight_delta`, `reference_entry_id`, `source_type`, `source_id`, `reason`, `occurred_at`).
- **BonusLedgerEntry (`bonus_point`)**: Bút toán sổ cái điểm thưởng bất biến (`entry_type`: `AWARD` | `REVERSAL`, `points`, `activity_type`, `reference_entry_id`, `reason`, `occurred_at`).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% các luồng API v2 và Worker của `permission_request`, `violation`, `bonus_point` (tạo/duyệt/từ chối/hủy đơn đồng bộ `meeting`/`homework`, ghi nhận `CHARGE`/`WAIVER` tự động & thủ công, ghi nhận `AWARD`/`REVERSAL`, cập nhật `monthly_stats`) hoạt động chính xác và vượt qua toàn bộ bộ kiểm thử tích hợp trên PostgreSQL thật.
- **SC-002**: Tổng số dư trên sổ cái (`total_charges - total_waivers` và `sum(points)`) luôn khớp 100% với bảng tổng hợp `monthly_stats`, không có sai lệch dù xảy ra lỗi giữa chừng hay retry từ Outbox Worker.
- **SC-003**: Công cụ kiểm tra kiến trúc (`tach check`), kiểm tra tĩnh (`ruff`, `ty`), và tuân thủ Hiến pháp (`0` `# noqa`, `0` `hasattr`/`getattr`, `0` `# type: ignore`) đạt 100% xanh.

## Assumptions

- Hạ tầng Pha 2, tầng đáy Pha 3, và tầng tài nguyên gốc Pha 4 (`MeetingEnrollmentPort`, `HomeworkDeadlinePort`, các sự kiện quá hạn/vắng/trễ) đã hoàn tất và ổn định.
- Lược đồ cơ sở dữ liệu đã ở phiên bản sau Pha 1 (`052_permission_state_machine` và `053_violation_bonus_ledgers` đã chuyển đổi bảng `permission_requests`, `violations`, `bonus_points`, và `monthly_stats` sang chuẩn mới).
- Thay đổi REST API v2 (chuyển từ soft-delete/put sang `approve`, `reject`, `cancel`, `waive`, `reverse`) được phép theo quyết định kiến trúc của dự án; Web Frontend sẽ được đồng bộ ở Pha 7.
