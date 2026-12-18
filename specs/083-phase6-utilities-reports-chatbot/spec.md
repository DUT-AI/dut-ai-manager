# Đặc tả Yêu cầu: PHA 6 — Xây lại Tầng Tiện ích, Báo cáo Tổng hợp & AI Agent (`zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`)

**Feature Branch**: `083-phase6-utilities-reports-chatbot`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "hãy tiếp tục build ## PHA 6: Xây lại Tầng Tiện ích, Báo cáo Tổng hợp & AI Agent"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tích hợp Zalo, Quản lý Thu phí/Hóa đơn & Chi tiêu Quỹ (`zalo`, `billing`, `expense`) (Priority: P1)

Quản trị viên và Thành viên có thể liên kết tài khoản Zalo / Bot để nhận thông báo; quản lý tạo/duyệt/theo dõi chi tiêu quỹ (`expense`); tạo hóa đơn thu quỹ/tiền phạt từ các bút toán vi phạm hiệu lực (`billing`), xem ma trận/tổng quan thu phí và tiếp nhận webhook thanh toán tự động (SePay) một cách lũy đẳng.

**Why this priority**: Ba phân hệ ở Tier 8 (`zalo`, `billing`, `expense`) tiêu thụ trực tiếp dữ liệu từ Pha 3–5 (`user`, `team`, `violation`) và cung cấp cổng giao tiếp (`ZaloMessagingPort`, `BillingQueryPort`, `ExpenseQueryPort`) cho Tier 9 (`reminder`, `report`) và Tier 10 (`chatbot`).

**Independent Test**: Có thể kiểm thử độc lập bằng cách liên kết Zalo / gửi tin qua `ZaloMessagingPort`, tạo hóa đơn lấy vi phạm chưa lập hóa đơn từ `ViolationQueryPort` và mô phỏng webhook SePay trùng mã giao dịch (không ghi nhận thanh toán 2 lần), và tạo/cập nhật/thống kê khoản chi `expense`.

**Acceptance Scenarios**:

1. **Given** người dùng có tài khoản Zalo hoặc mã liên kết Bot hợp lệ, **When** thực hiện liên kết hoặc nhận thông báo qua `ZaloMessagingPort` / webhook Zalo, **Then** hệ thống xác thực, lưu liên kết và trả về kết quả gửi rõ ràng mà không làm gián đoạn giao dịch khác khi dịch vụ ngoài lỗi.
2. **Given** thành viên có các bút toán vi phạm đang hiệu lực chưa lập hóa đơn trong kỳ, **When** Quản trị viên khởi tạo hoặc cập nhật hóa đơn (`billing`), **Then** hệ thống đối soát từ `ViolationQueryPort`, phát hành hóa đơn và ghi `InvoiceCreatedEvent` vào Outbox; khi nhận webhook SePay hợp lệ cùng `transaction_id`, hóa đơn chuyển sang đã thanh toán đúng 1 lần (lũy đẳng) và ghi `InvoicePaidEvent`.
3. **Given** Quản trị viên ghi nhận khoản chi tiêu (`expense`) theo quỹ và hạng mục, **When** tạo, cập nhật, duyệt hoặc xóa khoản chi, **Then** hệ thống lưu trữ nhất quán và trả về tổng chi chính xác qua `ExpenseQueryPort`.

---

### User Story 2 - Nhắc nhở Thông báo & Báo cáo Tổng hợp Pure CQRS (`reminder`, `report`) (Priority: P1)

Thành viên có thể xem danh sách thông báo In-App, đếm thông báo chưa đọc, đánh dấu đã đọc, quản lý đăng ký Web Push, và nhận các nhắc nhở định kỳ (hạn bài tập, buổi sinh hoạt sắp tới, hóa đơn chưa thanh toán) chạy trên Worker. Đồng thời Quản trị viên và Thành viên có thể xem nhanh các báo cáo tổng hợp (tổng quan ngày, thống kê tháng, điểm thưởng, vi phạm, danh hiệu, xu hướng hoạt động, bảng xếp hạng) mà không qua tầng Entity ghi dư thừa.

**Why this priority**: `reminder` và `report` nằm ở Tier 9, tổng hợp dữ liệu từ toàn bộ 13 phân hệ bên dưới (`user` đến `billing`/`expense`) và mở cổng `ReportQueryPort` cho AI Agent ở Tier 10.

**Independent Test**: Có thể kiểm thử độc lập bằng cách quản lý thông báo In-App & Push Subscription, kích hoạt tác vụ quét nhắc nhở qua Worker (chống spam trùng nhắc cho cùng sự kiện/giai đoạn), và gọi toàn bộ truy vấn phân tích trên `report` (`ReportQueryPort` và REST endpoints) để xác nhận số liệu khớp 100% với sổ cái và buổi họp.

**Acceptance Scenarios**:

1. **Given** người dùng có thông báo In-App và đăng ký Web Push, **When** xem danh sách thông báo, đếm chưa đọc, đánh dấu đã đọc hoặc đăng ký/bắn thử Web Push, **Then** trạng thái cập nhật chính xác và tách biệt theo từng người dùng.
2. **Given** có bài tập sắp hết hạn, buổi sinh hoạt sắp diễn ra hoặc hóa đơn sắp quá hạn, **When** tác vụ nhắc nhở định kỳ/trì hoãn chạy trên Leader Worker (hoặc kích hoạt thủ công), **Then** hệ thống gửi thông báo qua `NotificationDispatchPort` / `AsyncNotificationDispatcher` và đảm bảo không gửi trùng lặp cùng giai đoạn nhắc nhở.
3. **Given** Quản trị viên hoặc thành viên truy vấn báo cáo tổng quan ngày, báo cáo điểm thưởng/vi phạm, danh hiệu tháng, xu hướng hoạt động hoặc bảng xếp hạng (`ReportQueryPort`), **When** gọi API báo cáo, **Then** hệ thống truy vấn trực tiếp bất đồng bộ trả về DTO chính xác, chỉ bao gồm dữ liệu được phép truy cập theo quyền của chủ thể gọi.

---

### User Story 3 - Trợ lý AI ReAct Agent Giới hạn theo Chủ thể (`chatbot`) (Priority: P2)

Thành viên và Quản trị viên có thể tạo và tiếp tục các phiên hội thoại hỏi đáp với Trợ lý AI (hỗ trợ phản hồi streaming), nhận gợi ý câu hỏi nhanh, xem/xóa lịch sử phiên; mọi công cụ tra cứu dữ liệu mà AI Agent gọi đều bắt buộc truyền đối tượng chủ thể xác thực (`AuthPrincipal`) để khóa chặt quyền truy cập tới từng dòng dữ liệu.

**Why this priority**: `chatbot` là phân hệ đỉnh cùng (Tier 10) của toàn bộ đồ thị phụ thuộc (`tach.toml`). Hoàn thành `chatbot` khép kín 16/16 phân hệ của hệ thống mới.

**Independent Test**: Có thể kiểm thử độc lập bằng cách gửi tin nhắn chat qua phiên hội thoại (với LLM client giả lập gọi tool tra cứu), kiểm chứng dữ liệu hội thoại/tin nhắn được lưu bền vững, và kiểm chứng khi người dùng thường hỏi dữ liệu của người khác hoặc báo cáo quản trị thì Tool qua `contracts.py` từ chối truy cập theo đúng `AuthPrincipal`.

**Acceptance Scenarios**:

1. **Given** người dùng đã đăng nhập gửi tin nhắn mới trong một phiên hội thoại (mới hoặc đã có), **When** hệ thống thực thi vòng lặp suy luận ReAct qua `Agent`, **Then** tin nhắn người dùng và phản hồi trợ lý được lưu bền vững trong cùng giao dịch, đồng thời trả luồng sự kiện phản hồi (streaming) chính xác.
2. **Given** AI Agent quyết định gọi công cụ tra cứu (lịch họp, bài tập chưa nộp, vi phạm, điểm thưởng, hóa đơn, báo cáo, lịch trực, đơn từ), **When** công cụ thực thi, **Then** công cụ chỉ gọi qua cổng công khai `contracts.py` kèm `AuthPrincipal` của người đang chat, tuyệt đối không vượt quyền xem dữ liệu mật của thành viên khác.
3. **Given** người dùng xem danh sách phiên, xem chi tiết lịch sử tin nhắn hoặc xóa phiên hội thoại của người khác, **When** gọi API `chatbot`, **Then** hệ thống chỉ trả về hoặc cho phép thao tác trên phiên thuộc sở hữu của người đó (trừ khi có quyền quản trị hợp lệ).

---

### Edge Cases

- Webhook SePay thanh toán hóa đơn (`POST /billing/webhook/sepay`) gửi lặp lại nhiều lần với cùng mã giao dịch hoặc sai khóa xác thực webhook: Từ chối ngay nếu sai chữ ký/API key (`AuthenticationRequiredError` / `ForbiddenError`), và bỏ qua lũy đẳng nếu `transaction_id` đã được xử lý trước đó (không thanh toán trùng hoặc phát `InvoicePaidEvent` 2 lần).
- Lỗi kết nối tới API ngoài (Zalo Bot/OAuth, nhà cung cấp Web Push, LLM Provider trong `chatbot`): Được cô lập rõ ràng bằng lỗi miền/trạng thái thất bại có kiểm soát, không làm rò rỉ bí mật (`ZALO_APP_SECRET`, `GEMINI_API_KEY`, `VAPID_PRIVATE_KEY`, `SEPAY_API_KEY`) ra phản hồi hoặc log.
- Người dùng thường (không phải quản trị viên) nhờ AI Agent (`chatbot`) tra cứu số dư vi phạm, hóa đơn hoặc bài tập của một `user_id` khác: Cổng `contracts.py` tự động chặn bằng `ForbiddenError` dựa trên `AuthPrincipal` và trả thông báo an toàn cho mô hình, ngăn lộ dữ liệu (IDOR / privilege escalation).
- Người dùng nhấn kích hoạt nhắc nhở hoặc cron Worker chạy nhiều instance cùng lúc: Chỉ Leader Worker chạy lịch định kỳ và cơ chế ghi nhận giai đoạn nhắc nhở ngăn gửi spam trùng lặp.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI di cư hoàn toàn 6 phân hệ còn lại (`zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`) sang kiến trúc Full Async + CQRS, xóa bỏ toàn bộ file `use_cases.py` gom cục cũ, phiên bản đồng bộ, và không sử dụng `ContextVar` hay static `EventBus`.
- **FR-002**: Ba phân hệ Tier 8 (`zalo`, `billing`, `expense`) PHẢI dùng `AsyncUnitOfWork` cho thao tác ghi, Pure Async SQL Projection cho thao tác đọc, hiện thực hóa đầy đủ `ZaloMessagingPort`, `BillingQueryPort`, `ExpenseQueryPort` trong `contracts.py`, và hỗ trợ lũy đẳng cho webhook SePay / Zalo.
- **FR-003**: Phân hệ `reminder` PHẢI hiện thực hóa `NotificationDispatchPort`, tách biệt hoàn toàn dữ liệu thông báo & Web Push theo từng người dùng, và đưa toàn bộ lịch quét nhắc nhở định kỳ (bài tập, sinh hoạt, hóa đơn, dọn dẹp thông báo cũ) lên Leader Worker (`WorkerCronCoordinator` / Outbox).
- **FR-004**: Phân hệ `report` PHẢI là Pure CQRS Read Module (không tạo Entity/Repository ghi giả tạo), hiện thực hóa `ReportQueryPort` bằng Pure Async SQL Analytics Queries, và kiểm tra quyền truy cập theo `AuthPrincipal`.
- **FR-005**: Phân hệ `chatbot` PHẢI giữ vòng lặp ReAct, quản lý ngân sách ngữ cảnh và chống lặp vô hạn thuần trong Domain Service `Agent` (không nhúng vào Command/Use Case), lưu phiên/tin nhắn qua `AsyncUnitOfWork`, và mọi AI Tools chỉ gọi qua `contracts.py` của các tầng dưới với `AuthPrincipal` bắt buộc.
- **FR-006**: Toàn bộ 16/16 phân hệ trong `backend/app/` PHẢI vượt qua kiểm tra biên giới phụ thuộc `tach check`, không import chéo nội bộ module khác, không chứa `# noqa`, `hasattr`, `getattr`, `# type: ignore`, `HTTPException` trong `application/`, hoặc `fastapi`/`sqlalchemy` trong `domain/` & `application/`.
- **FR-007**: Toàn bộ 6 phân hệ Pha 6 PHẢI được đăng ký Dishka providers và gắn router lên `app/main.py`, đăng ký các Worker cron jobs & Outbox consumers lên `app/worker/main.py`, và thêm vào `strict_enforced_paths` trong `backend/tach.toml` (đạt 16/16 module được bảo vệ).
- **FR-008**: Hệ thống PHẢI xóa bỏ toàn bộ các tệp legacy/tương thích còn sót lại từ kiến trúc cũ (sync `use_cases`, `EventBus` cũ, `ContextVar` cũ) để đảm bảo không còn code chết hoặc đường chạy song song sau khi kết thúc Pha 6.

### Key Entities

- **ZaloLink / BindCode (`zalo`)**: Trạng thái liên kết Zalo Mini App / Zalo Bot của người dùng.
- **Invoice & InvoiceItem (`billing`)**: Hóa đơn thu phí/phạt theo kỳ và từng dòng tham chiếu vi phạm/khoản thu cùng trạng thái thanh toán SePay.
- **Expense (`expense`)**: Khoản chi tiêu quỹ câu lạc bộ (mã quỹ, hạng mục, số tiền, trạng thái duyệt, thời điểm chi).
- **Notification & PushSubscription (`reminder`)**: Thông báo In-App và đăng ký Web Push của người dùng kèm trạng thái đọc và dấu mốc chống nhắc trùng.
- **Report Views (`report`)**: Các góc nhìn phân tích chỉ đọc (Daily Summary, Monthly Leaderboard, Bonus/Violation Reports, Activity Trend, Titles).
- **ChatSession & ChatMessage (`chatbot`)**: Phiên hội thoại và lịch sử tin nhắn cùng metadata gọi công cụ của ReAct Agent.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% các luồng nghiệp vụ và API của `zalo`, `billing`, `expense`, `reminder`, `report`, và `chatbot` hoạt động ổn định và vượt qua toàn bộ bộ kiểm thử tích hợp trên PostgreSQL thật (bao gồm webhook SePay lũy đẳng, quét nhắc nhở không spam trùng, truy vấn báo cáo phân tích, và chatbot ReAct Agent kiểm soát quyền theo `AuthPrincipal`).
- **SC-002**: Tất cả **16/16 phân hệ** trong toàn bộ dự án đạt 100% xanh với `tach check`, `ruff check`, `ty check`, kiểm thử kiến trúc AST, và `0` vi phạm Hiến pháp v1.15.0 (`0` `# noqa`, `0` `hasattr`/`getattr`, `0` `# type: ignore`).
- **SC-003**: AI Agent (`chatbot`) từ chối thành công 100% các tình huống yêu cầu truy cập dữ liệu trái thẩm quyền của người dùng khác thông qua `Principal`-scoped tools.

## Assumptions

- Toàn bộ 10 phân hệ của Pha 3–5 (`user`, `rbac`, `team`, `auth`, `meeting`, `homework`, `duty`, `permission_request`, `violation`, `bonus_point`) đã hoàn tất di cư và đang chạy ổn định trên PostgreSQL thật.
- Tích hợp dịch vụ bên thứ ba (Zalo API, Web Push VAPID, Gemini/LLM API, SePay Webhook) được kiểm thử thông qua port/client abstraction giả lập an toàn trong integration tests, còn cấu hình thật lấy qua `app.core.config.Settings`.
- Việc sinh lại TypeScript types (`openapi.json` -> `npm run generate:api`) và cập nhật UI trên `frontend/` được thực hiện ở Pha 7 (Cutover Gate) sau khi Pha 6 đóng cổng.
