# Feature Specification: Pha 2 — Xây Mới Tầng Lõi Bất Đồng Bộ, Đơn Vị Giao Dịch & Tiến Trình Nền Độc Lập

**Feature Branch**: `079-phase2-async-core-outbox-worker`

**Created**: 2026-12-16

**Status**: Draft (Clarified)

**Input**: User description: "hãy triển khai PHA 2: Đập & Xây mới 100% Tầng Core & Hạ tầng (core/ + shared/). Mục tiêu: Thay thế dứt điểm bộ khung nửa Sync/Async cũ bằng bộ khung Full Async thế hệ mới trước khi chạm vào bất kỳ module nghiệp vụ nào."

## Clarifications

### Session 2026-12-16

- Q: Xử lý sự kiện `DEAD_LETTER` trong Outbox như thế nào? → A: Ghi nhận trạng thái `DEAD_LETTER` khi vượt ngưỡng thử lại, đồng thời cung cấp sẵn lệnh/hàm nội bộ phát lại (Replay) đưa sự kiện về `PENDING` và đặt lại `retry_count = 0`.
- Q: Điều phối tác vụ định thời (Cron) khi có nhiều Worker chạy song song như thế nào? → A: Các tác vụ định thời (Cron) đảm bảo chỉ chạy trên **1 Worker duy nhất** (qua khóa phân tán điều phối), trong khi các tác vụ xử lý Outbox và hàng đợi khác có thể chạy song song trên nhiều Worker an toàn.
- Q: Phạm vi "Đập & Xây mới" tầng Core trong lúc chưa di cư các phân hệ Pha 3–6? → A: Xóa bỏ dứt điểm bộ khung cũ ngay ở Pha 2; cổng nghiệm thu Pha 2 chỉ kiểm định Core + Outbox + Worker mới, các phân hệ nghiệp vụ sẽ được bật lại và kiểm định lần lượt khi hoàn thành di cư ở Pha 3–6.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Vận hành giao dịch dữ liệu bất đồng bộ toàn phần và lưu sự kiện nguyên tử (Priority: P1)

Là một phân hệ nghiệp vụ thế hệ mới (từ Pha 3 đến Pha 6), khi thực hiện một thao tác ghi dữ liệu, tôi cần một Đơn vị Giao dịch (Unit of Work) bất đồng bộ tường minh: tự động thu thập toàn bộ sự kiện nghiệp vụ phát sinh từ các thực thể cốt lõi (`AggregateRoot`), lưu đồng thời cả thay đổi dữ liệu lẫn các bản ghi sự kiện vào Hàng đợi Giao dịch (Outbox) trong cùng một giao dịch nguyên tử, và hoàn tất giao dịch một cách rõ ràng (chỉ mở giao dịch ghi khi thực sự ghi, không tự động lưu ngầm cho các thao tác chỉ đọc), để đảm bảo 100% không xảy ra tình trạng mất sự kiện hoặc phát sinh thông báo ma khi giao dịch thất bại.

**Why this priority**: Đây là trái tim của toàn bộ kiến trúc mới; nếu nền tảng giao dịch bất đồng bộ và Outbox nguyên tử chưa hoàn thiện, không một phân hệ nghiệp vụ nào ở các pha sau có thể hoạt động tin cậy.

**Independent Test**: Có thể kiểm thử độc lập bằng cách thực thi một lệnh ghi mẫu qua Đơn vị Giao dịch mới trên cơ sở dữ liệu thật: (1) trường hợp thành công -> dữ liệu và sự kiện Outbox cùng được lưu bền vững; (2) trường hợp ném lỗi giữa chừng -> cả dữ liệu lẫn sự kiện Outbox đều bị hủy bỏ hoàn toàn (rollback 100%), không có sự kiện nào lọt ra ngoài.

**Acceptance Scenarios**:

1. **Given** Một thao tác ghi hợp lệ làm thay đổi thực thể cốt lõi và phát sinh sự kiện tích hợp, **When** Đơn vị Giao dịch hoàn tất (commit), **Then** Trạng thái thực thể và bản ghi sự kiện trong Outbox đều được lưu đồng thời và sẵn sàng cho tiến trình nền xử lý.
2. **Given** Một thao tác ghi đã phát sinh sự kiện nhưng gặp lỗi nghiệp vụ hoặc lỗi hệ thống trước khi kết thúc, **When** Đơn vị Giao dịch hủy bỏ (rollback), **Then** Không có bất kỳ thay đổi dữ liệu hay bản ghi sự kiện nào được lưu lại.
3. **Given** Một thao tác chỉ đọc dữ liệu, **When** Hệ thống thực thi truy vấn qua phiên làm việc bất đồng bộ, **Then** Hệ thống không mở giao dịch ghi và không làm nghẽn luồng xử lý chung khi có nhiều yêu cầu đồng thời.

---

### User Story 2 - Tách biệt tiến trình nền độc lập xử lý Outbox, thông báo đa kênh và lịch định thời (Priority: P1)

Là người vận hành hệ thống, tôi cần toàn bộ việc phát tán sự kiện từ Hàng đợi Giao dịch (Outbox), gửi thông báo đa kênh (trong ứng dụng, Discord, Zalo, Web Push, Email) và thực thi các tác vụ định thời chạy trên một **tiến trình nền (Worker) hoàn toàn độc lập** với máy chủ phục vụ API Web. Các tác vụ xử lý Outbox và hàng đợi thông thường có thể chạy song song trên nhiều Worker mà không xử lý trùng lặp; các tác vụ định thời (Cron) đảm bảo chỉ thực thi trên duy nhất một Worker; khi dịch vụ bên ngoài gián đoạn, hệ thống tự động thử lại giãn cách và chuyển sang `DEAD_LETTER` nếu vượt ngưỡng, kèm công cụ phát lại (Replay) an toàn.

**Why this priority**: Giải quyết dứt điểm nút thắt lớn nhất của kiến trúc cũ là việc chạy tác vụ nền ngay trong tiến trình Web và dùng chung phiên kết nối dữ liệu đã đóng.

**Independent Test**: Có thể kiểm thử độc lập bằng cách: (1) đưa một sự kiện thông báo vào Outbox trong trạng thái kênh gửi ngoài bị gián đoạn -> xác minh API phản hồi tức thì, Worker tự động thử lại theo lịch giãn cách, chuyển `DEAD_LETTER` khi vượt ngưỡng và phát lại thành công qua hàm Replay khi kênh ngoài phục hồi; (2) kích hoạt 2 Worker đồng thời -> xác minh mỗi sự kiện Outbox chỉ xử lý đúng 1 lần và tác vụ Cron chỉ chạy trên 1 Worker giữ khóa điều phối.

**Acceptance Scenarios**:

1. **Given** Một sự kiện thông báo mới được ghi vào Outbox ở trạng thái chờ xử lý, **When** Tiến trình Worker độc lập quét và xử lý sự kiện, **Then** Tiến trình Worker tự mở phiên làm việc dữ liệu riêng để lưu thông báo nội bộ và phân phối ra các kênh bên ngoài, sau đó đánh dấu sự kiện đã hoàn tất.
2. **Given** Kênh gửi thông báo bên ngoài gặp sự cố liên tục vượt quá ngưỡng thử lại tối đa, **When** Worker xử lý lần cuối thất bại, **Then** Sự kiện được chuyển sang trạng thái `DEAD_LETTER` kèm thông tin lỗi gần nhất; khi gọi lệnh phát lại (Replay), sự kiện quay về trạng thái chờ xử lý với bộ đếm thử lại bằng 0 và được giao thành công khi kênh ngoài hoạt động lại.
3. **Given** Nhiều bản sao Worker cùng chạy song song, **When** Các Worker cùng kiểm tra Hàng đợi Giao dịch và lịch Cron, **Then** Mỗi sự kiện Outbox chỉ bị khóa và xử lý bởi duy nhất một Worker tại một thời điểm, và mỗi kỳ chạy Cron chỉ thực thi bởi duy nhất một Worker giữ quyền điều phối.

---

### User Story 3 - Làm sạch nền tảng lõi, bảo mật cổng giao tiếp và kích hoạt hàng rào kiểm soát tự động (Priority: P2)

Là kiến trúc sư và lập trình viên dự án, tôi cần xóa bỏ dứt điểm các thành phần lõi cũ gây ràng buộc ngầm (lớp truy cập dữ liệu đồng bộ cũ, hệ thống sự kiện tĩnh toàn cục, biến ngữ cảnh ẩn danh tính người dùng, bộ lập lịch nhúng trong máy chủ Web), hoàn thiện cổng giao tiếp gốc bảo mật (ẩn dữ liệu nhạy cảm trong nhật ký lỗi, truyền tường minh danh tính người thực hiện, ánh xạ lỗi nghiệp vụ chuẩn), và bật hàng rào kiểm soát chất lượng tự động ở mức không khoan nhượng cho toàn bộ tầng lõi mới.

**Why this priority**: Đúng theo nguyên tắc thác nước "đập xây mới một lần — không duy trì hai bộ khung song song gây phình code và sửa đi sửa lại".

**Independent Test**: Có thể kiểm thử độc lập bằng cách khởi động máy chủ API và tiến trình Worker mới, kích hoạt các lỗi nghiệp vụ chuẩn và kiểm tra định dạng phản hồi + nhật ký đã che dấu thông tin nhạy cảm, đồng thời chạy bộ kiểm định ranh giới kiến trúc và kiểm tra tĩnh toàn bộ tầng lõi mới với kết quả 0 vi phạm.

**Acceptance Scenarios**:

1. **Given** Máy chủ API nhận một yêu cầu gặp lỗi xác thực, lỗi nghiệp vụ chuẩn hoặc lỗi dữ liệu đầu vào có chứa mật khẩu/mã bí mật, **When** Bộ xử lý lỗi toàn cục phản hồi và ghi nhật ký, **Then** Người dùng nhận đúng thông báo lỗi theo quy chuẩn và toàn bộ giá trị nhạy cảm trong nhật ký đều bị che dấu.
2. **Given** Toàn bộ tệp thuộc tầng lõi và hạ tầng dùng chung mới, **When** Chạy bộ kiểm tra chất lượng và ranh giới kiến trúc tự động, **Then** Không còn tồn tại bất kỳ thành phần lõi cũ đã khai tử nào và 0 vi phạm ranh giới phụ thuộc hay kiểu dữ liệu tĩnh.

---

### Edge Cases

- **Xử lý hết ngưỡng thử lại trên Outbox & Replay an toàn**: Sự kiện `DEAD_LETTER` không làm nghẽn các sự kiện hợp lệ khác; lệnh Replay chỉ cho phép phát lại các sự kiện đang ở trạng thái `DEAD_LETTER` (từ chối nếu sự kiện đã `COMPLETED` hoặc đang `PROCESSING`).
- **Tắt máy chủ Web hoặc Worker giữa chừng (Graceful Shutdown)**: Khi nhận tín hiệu dừng hệ thống, tiến trình API và Worker phải giải phóng khóa điều phối Cron, đóng kết nối dữ liệu và bộ nhớ đệm ngăn nắp.
- **Mất kết nối dữ liệu nhàn rỗi**: Bể kết nối dữ liệu bất đồng bộ phải có cơ chế kiểm tra kết nối sống trước khi sử dụng và tái tạo kết nối định kỳ để không gặp lỗi đứt kết nối ngầm khi ít tải.
- **Ranh giới giữa tầng miền thuần túy và tầng hạ tầng dùng chung**: Mọi tiện ích truy vấn gắn với công nghệ lưu trữ dữ liệu phải được đưa ra khỏi thư mục miền dùng chung sang thư mục hạ tầng dùng chung.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST loại bỏ hoàn toàn cơ chế kết nối cơ sở dữ liệu đồng bộ cũ, lớp kho lưu trữ nền tảng dùng chung cũ và bộ lập lịch nhúng trong máy chủ Web, thay thế bằng cơ chế kết nối bất đồng bộ toàn phần có cấu hình giới hạn bể kết nối, kiểm tra kết nối sống trước khi dùng và chu kỳ làm mới kết nối.
- **FR-002**: Hệ thống MUST cung cấp một Đơn vị Giao dịch (Unit of Work) bất đồng bộ tường minh: mọi thao tác ghi đều nằm trong phạm vi giao dịch rõ ràng, tự động thu thập sự kiện phát sinh từ các thực thể gốc (`AggregateRoot`) khi giao dịch thành công để ghi xuống bảng Hàng đợi Giao dịch (`outbox_events`) trong cùng giao dịch nguyên tử, và hủy bỏ toàn bộ khi có ngoại lệ.
- **FR-003**: Hệ thống MUST loại bỏ hoàn toàn hệ thống phát sự kiện tĩnh toàn cục và cơ chế truyền ngữ cảnh container ẩn trong biến toàn cục; toàn bộ thông tin người thực hiện (`AuthPrincipal`) MUST được truyền tường minh từ cổng vào xuống lớp xử lý, không dùng biến ngữ cảnh ngầm.
- **FR-004**: Hệ thống MUST cung cấp một tiến trình nền (Worker) chạy tách biệt hoàn toàn với máy chủ Web, hỗ trợ chạy song song nhiều Worker cho hàng đợi Outbox và tác vụ nền nhờ cơ chế khóa hàng an toàn đảm bảo mỗi sự kiện chỉ được xử lý bởi duy nhất một Worker tại một thời điểm.
- **FR-005**: Tiến trình Worker MUST áp dụng cơ chế thử lại tự động với thời gian chờ tăng dần (exponential backoff) khi gửi thất bại, ghi nhận thông tin lỗi gần nhất, chuyển sang trạng thái `DEAD_LETTER` khi vượt quá ngưỡng thử lại tối đa, và cung cấp lệnh/hàm nội bộ phát lại (Replay) đưa sự kiện `DEAD_LETTER` trở lại trạng thái chờ xử lý với bộ đếm thử lại bằng 0.
- **FR-006**: Tiến trình Worker MUST đảm nhận toàn bộ việc phát thông báo đa kênh (lưu thông báo nội bộ, Discord, Zalo, Web Push, Email) bằng phiên làm việc dữ liệu bất đồng bộ riêng biệt của chính Worker, và đảm bảo mọi tác vụ định thời (Cron) chỉ thực thi trên duy nhất một Worker giữ quyền điều phối phân tán.
- **FR-007**: Hệ thống MUST cung cấp lớp cơ sở thực thể gốc (`AggregateRoot`) hỗ trợ ghi nhận sự kiện nội tại và bộ đếm phiên bản chống xung đột đồng thời, đồng thời đưa toàn bộ tiện ích dựng truy vấn dữ liệu từ thư mục miền dùng chung sang thư mục hạ tầng dùng chung.
- **FR-008**: Cổng giao tiếp gốc của máy chủ Web MUST xử lý tập trung mọi lỗi nghiệp vụ chuẩn (`DomainError`), lỗi dữ liệu đầu vào và lỗi hệ thống, ánh xạ đúng mã trạng thái, đồng thời che dấu tự động mọi trường nhạy cảm trong nội dung yêu cầu trước khi ghi nhật ký.
- **FR-009**: Cổng nghiệm thu Pha 2 MUST kiểm định trực tiếp Tầng Lõi (`core/` + `shared/`), luồng `AggregateRoot -> AsyncUoW -> Outbox -> Worker -> Notification` và luồng Replay `DEAD_LETTER`; các phân hệ nghiệp vụ chưa di cư sẽ được kết nối và kiểm định lần lượt theo lộ trình Pha 3–6.
- **FR-010**: Hệ thống MUST kích hoạt kiểm tra tự động toàn bộ tầng lõi mới về: ranh giới phụ thuộc kiến trúc, quy tắc không dùng thời gian thiếu múi giờ, quy tắc chuẩn bất đồng bộ và kiểm tra kiểu tĩnh nghiêm ngặt.

### Key Entities

- **Đơn vị Giao dịch Bất đồng bộ (Async Unit of Work)**: Thành phần quản lý ranh giới giao dịch dữ liệu bất đồng bộ, chịu trách nhiệm commit/rollback nguyên tử và đồng bộ hóa sự kiện phát sinh xuống bảng Outbox.
- **Thực thể Gốc (Aggregate Root)**: Lớp cơ sở cho mọi thực thể nghiệp vụ trung tâm trong kiến trúc mới, nắm giữ danh sách sự kiện miền nội tại chờ phát hành và số phiên bản kiểm soát đồng thời.
- **Tiến trình Nền Độc lập (Dedicated Worker)**: Tiến trình hệ thống chạy độc lập với Web API, thực thi quét Outbox, xử lý hàng đợi tác vụ trì hoãn/định thời (chỉ 1 Worker chạy Cron) và phân phối thông báo đa kênh.
- **Bộ Điều phối Thông báo Bất đồng bộ (Async Notification Dispatcher)**: Thành phần nhận sự kiện thông báo trên Worker, mở giao dịch lưu thông báo nội bộ và phân tán an toàn ra các kênh bên ngoài.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% thao tác kết nối cơ sở dữ liệu và bộ nhớ đệm ở tầng lõi mới vận hành hoàn toàn bất đồng bộ, không còn bất kỳ kết nối đồng bộ, biến ngữ cảnh ẩn hay khóa tĩnh toàn cục nào sót lại trong tầng lõi.
- **SC-002**: 100% trường hợp giao dịch ghi gặp lỗi giữa chừng đều hủy bỏ trọn vẹn cả dữ liệu lẫn sự kiện Outbox (0 sự kiện ma lọt ra ngoài); 100% sự kiện Outbox hợp lệ được Worker xử lý thành công, chuyển đúng trạng thái `DEAD_LETTER` sau ngưỡng thử lại khi lỗi liên tục, và phát lại thành công 100% qua cơ chế Replay.
- **SC-003**: Khi chạy đồng thời 2 tiến trình Worker, 100% sự kiện Outbox chỉ được xử lý duy nhất 1 lần (0 xử lý trùng lặp) và tác vụ Cron chỉ thực thi bởi đúng 1 Worker giữ khóa điều phối.
- **SC-004**: 100% tệp thuộc tầng lõi và hạ tầng dùng chung mới vượt qua toàn bộ bộ kiểm định ranh giới kiến trúc, kiểm tra kiểu tĩnh và kiểm tra chuẩn bất đồng bộ với 0 vi phạm.

## Assumptions

- Chuỗi nâng cấp cơ sở dữ liệu ở Pha 1 (bao gồm bảng `outbox_events`) đã được chốt và sẵn sàng trên cơ sở dữ liệu kiểm thử thực tế.
- Hạ tầng Redis và PostgreSQL hiện có của dự án được dùng làm nền tảng cho Worker, khóa điều phối Cron (Leader Lock) và lưu trữ Outbox.
- Mọi dấu thời gian trong toàn bộ tầng lõi và Worker tiếp tục tuân thủ tuyệt đối chuẩn UTC có nhận biết múi giờ.
