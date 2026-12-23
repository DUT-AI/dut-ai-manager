# Đặc tả Yêu cầu: PHA 3 — Xây lại Tầng Đáy (Định danh, Phân quyền & Tổ chức)

**Feature Branch**: `080-phase3-identity-rbac-team`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "XÂY DỰNG PHA 3: Xây lại Tầng Đáy — Định danh, Phân quyền & Tổ chức"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Quản lý Hồ sơ & Vòng đời Người dùng (`user`) (Priority: P1)

Quản trị viên và thành viên có thể tạo mới, tra cứu, cập nhật hồ sơ cá nhân (tên, ảnh đại diện, múi giờ, thông tin liên hệ), nhập danh sách người dùng hàng loạt từ tệp bảng tính, và vô hiệu hóa tài khoản người dùng trên nền kiến trúc bất đồng bộ mới.

**Why this priority**: Người dùng (`user`) là thực thể gốc ở tầng thấp nhất (Tier 1). Mọi phân hệ khác (phân quyền, xác thực, tổ chức nhóm, sinh hoạt, bài tập, điểm thưởng) đều phụ thuộc vào thông tin định danh và trạng thái hoạt động của người dùng.

**Independent Test**: Có thể kiểm thử độc lập thông qua các luồng tạo, cập nhật, tìm kiếm/phân trang, import hàng loạt và vô hiệu hóa người dùng, đồng thời kiểm tra cổng truy vấn công khai trả về đúng thông tin tóm tắt/liên hệ và phát sinh sự kiện tích hợp khi đăng ký, cập nhật múi giờ hoặc vô hiệu hóa.

**Acceptance Scenarios**:

1. **Given** quản trị viên cung cấp thông tin người dùng hợp lệ, **When** thực hiện tạo người dùng mới, **Then** hồ sơ người dùng được lưu trữ nguyên tử cùng sự kiện đăng ký người dùng trong Outbox để kích hoạt các bước khởi tạo tài khoản và gán vai trò mặc định.
2. **Given** danh sách người dùng hợp lệ từ tệp import, **When** quản trị viên thực hiện import hàng loạt, **Then** hệ thống phân tích, kiểm tra hợp lệ từng dòng, tạo các người dùng mới và báo cáo rõ số lượng thành công cùng chi tiết lỗi của các dòng không hợp lệ (nếu có).
3. **Given** người dùng đang hoạt động, **When** người dùng cập nhật ảnh đại diện hoặc múi giờ cá nhân, **Then** thay đổi được lưu bền vững và thay đổi múi giờ phát sinh sự kiện đồng bộ cho các phân hệ liên quan.
4. **Given** người dùng đang hoạt động, **When** quản trị viên vô hiệu hóa người dùng, **Then** trạng thái hoạt động chuyển sang ngưng hoạt động và sự kiện vô hiệu hóa được ghi nhận vào Outbox.
5. **Given** hệ thống cần danh sách người dùng có lọc và phân trang, **When** gọi truy vấn danh sách hoặc chi tiết người dùng, **Then** dữ liệu trả về đầy đủ, chính xác theo bộ lọc mà không cần tải toàn bộ đồ thị đối tượng nghiệp vụ.

---

### User Story 2 - Quản lý Vai trò, Quyền hạn & API Key (`rbac`) (Priority: P1)

Quản trị viên có thể định nghĩa vai trò, gán quyền hạn cho vai trò, gán hoặc thu hồi vai trò cho người dùng, và quản lý khóa truy cập tự động (API Key) để kiểm soát quyền truy cập toàn hệ thống theo mô hình RBAC.

**Why this priority**: Phân quyền (`rbac`) là nền tảng bảo mật bắt buộc để mọi endpoint và tác nhân trong hệ thống xác định được quyền hạn của chủ thể thực thi.

**Independent Test**: Có thể kiểm thử độc lập bằng cách tạo vai trò với tập quyền cụ thể, gán cho người dùng, tạo API Key và xác minh cổng kiểm tra quyền trả về đúng danh sách vai trò và tập quyền hợp nhất.

**Acceptance Scenarios**:

1. **Given** quản trị viên tạo hoặc cập nhật vai trò với danh sách quyền hạn, **When** lưu vai trò, **Then** hệ thống lưu cấu hình vai trò và danh sách quyền tương ứng, từ chối trùng lặp mã vai trò.
2. **Given** người dùng mới được tạo hoặc cần điều chỉnh quyền, **When** gán vai trò mặc định hoặc cập nhật danh sách vai trò cho người dùng, **Then** cổng truy vấn quyền trả về chính xác tập vai trò và tập quyền hiệu lực của người dùng đó.
3. **Given** một API Key hợp lệ đang hoạt động, **When** hệ thống xác thực khóa này qua cổng phân quyền, **Then** trả về thông tin định danh khóa cùng vai trò và tập quyền gắn với khóa; nếu khóa không tồn tại, bị thu hồi hoặc hết hạn thì từ chối xác thực.

---

### User Story 3 - Xác thực, Quản lý Phiên & Tài khoản (`auth`) (Priority: P1)

Người dùng có thể đăng nhập bằng tài khoản/mật khẩu (hoặc định danh liên kết hợp lệ), làm mới phiên làm việc bằng Refresh Token, xem thông tin bản thân, đổi mật khẩu và yêu cầu đặt lại mật khẩu khi quên; mọi yêu cầu bảo vệ đều giải mã trực tiếp chủ thể bất biến (`AuthPrincipal`) từ token hoặc API Key.

**Why this priority**: Xác thực (`auth`) là cửa ngõ bảo mật của toàn bộ API Gateway mới. Hoàn thành phân hệ này cho phép bật lại xác thực thực tế trên ứng dụng FastAPI mới.

**Independent Test**: Có thể kiểm thử độc lập qua vòng đời đầy đủ: tạo tài khoản (hoặc kích hoạt tự động từ sự kiện đăng ký), đăng nhập nhận Access/Refresh Token, gọi endpoint `/me` với token, làm mới token, đổi mật khẩu, yêu cầu quên mật khẩu và kiểm tra thông báo được xử lý qua Worker.

**Acceptance Scenarios**:

1. **Given** người dùng có tài khoản đang hoạt động và mật khẩu đúng, **When** thực hiện đăng nhập, **Then** hệ thống cấp cặp Access Token và Refresh Token hợp lệ kèm thông tin chủ thể.
2. **Given** người dùng cung cấp sai mật khẩu hoặc tài khoản đã bị vô hiệu hóa, **When** thực hiện đăng nhập, **Then** hệ thống từ chối truy cập với lỗi xác thực rõ ràng và không rò rỉ thông tin nhạy cảm.
3. **Given** người dùng có Refresh Token còn hạn và chưa bị thu hồi, **When** yêu cầu làm mới phiên, **Then** hệ thống cấp Access Token (và Refresh Token mới theo chính sách xoay vòng) hợp lệ.
4. **Given** người dùng gửi yêu cầu quên mật khẩu hoặc được tạo tài khoản mới kèm mật khẩu tạm, **When** giao dịch hoàn tất, **Then** sự kiện tương ứng được đưa vào Outbox và Worker gửi thông báo bất đồng bộ mà không làm chậm phản hồi API.
5. **Given** request mang Bearer Token hợp lệ hoặc `X-API-Key` hợp lệ, **When** đi qua tầng xác thực của Gateway, **Then** hệ thống tạo ra đối tượng chủ thể bất biến chứa `user_id`, vai trò và tập quyền mà không phụ thuộc trạng thái toàn cục ngầm.

---

### User Story 4 - Quản lý Tổ chức Nhóm (`team`) (Priority: P2)

Quản trị viên và trưởng nhóm có thể tạo nhóm, cập nhật thông tin nhóm, chỉ định trưởng nhóm, thêm hoặc xóa thành viên khỏi nhóm, và tra cứu danh sách nhóm cũng như các nhóm mà một người dùng đang tham gia.

**Why this priority**: Tổ chức nhóm (`team`) là cấu trúc tổ chức cơ bản phục vụ phân công bài tập, sinh hoạt và thống kê ở các pha sau, chỉ đứng sau định danh, phân quyền và xác thực.

**Independent Test**: Có thể kiểm thử độc lập qua việc tạo nhóm, gán trưởng nhóm, thêm/bớt thành viên, xóa nhóm và kiểm tra cổng truy vấn nhóm trả về đúng danh sách thành viên và danh sách nhóm của người dùng.

**Acceptance Scenarios**:

1. **Given** thông tin nhóm hợp lệ và danh sách thành viên/trưởng nhóm tồn tại, **When** tạo hoặc cập nhật nhóm, **Then** nhóm và quan hệ thành viên được lưu nhất quán.
2. **Given** nhóm đang tồn tại, **When** thêm hoặc xóa thành viên khỏi nhóm, **Then** danh sách thành viên của nhóm được cập nhật chính xác và từ chối thao tác nếu thành viên không tồn tại.
3. **Given** các phân hệ khác cần tra cứu nhóm của người dùng hoặc thông tin nhiều nhóm theo danh sách ID, **When** gọi cổng truy vấn công khai của `team`, **Then** trả về đúng dữ liệu tóm tắt nhóm bất biến.

---

### Edge Cases

- Người dùng bị vô hiệu hóa (`is_active = false`): Không thể đăng nhập mới, không thể làm mới token, và các request dùng token/API key cũ của người dùng bị vô hiệu hóa phải bị từ chối truy cập.
- Import người dùng trùng email hoặc dữ liệu thiếu/sai định dạng: Hệ thống không làm hỏng toàn bộ lô hợp lệ hoặc báo lỗi rõ ràng từng dòng vi phạm theo quy tắc nhập liệu hiện hành, không để lại tài khoản mồ côi.
- Tài khoản được tạo tự động khi có sự kiện `UserRegisteredEvent` nhưng bản ghi tài khoản đã tồn tại (xử lý lặp / idempotency từ Outbox): Worker xử lý an toàn, không tạo trùng lặp hoặc gây lỗi vĩnh viễn.
- Xung đột cập nhật đồng thời trên cùng thực thể (Optimistic Locking / version mismatch) hoặc trùng khóa duy nhất (email, role code, team name): Hệ thống trả về lỗi miền chuẩn hóa (`ConcurrencyConflictError`, `ResourceConflictError`) với mã HTTP tương ứng thay vì lỗi 500.
- Dữ liệu nhạy cảm (`password`, `temporary_password`, `reset_token`, `access_token`, `refresh_token`, `api_key`): Tuyệt đối không xuất hiện dưới dạng rõ trong log lỗi hay thông báo trả về khi có ngoại lệ.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI di cư hoàn toàn 4 phân hệ `user`, `rbac`, `team`, và `auth` sang kiến trúc Full Async, tách biệt rõ ràng luồng ghi (Command) và luồng đọc (Query), không sử dụng phiên bản đồng bộ hay cơ chế lưu ngữ cảnh ngầm (`ContextVar`).
- **FR-002**: Mọi thao tác ghi (Command) trong 4 phân hệ PHẢI thực thi bên trong đơn vị công việc bất đồng bộ tường minh (`AsyncUnitOfWork`), tự động thu thập và lưu sự kiện miền/tích hợp vào bảng Outbox trong cùng giao dịch cơ sở dữ liệu.
- **FR-003**: Mọi thao tác đọc (Query) cho API danh sách, chi tiết và cổng truy vấn liên phân hệ PHẢI truy xuất trực tiếp dữ liệu chiếu (Projection) bất đồng bộ sang Read DTO bất biến, không nạp dư thừa toàn bộ Aggregate ghi.
- **FR-004**: Mỗi phân hệ trong 4 phân hệ PHẢI hiện thực hóa đầy đủ các cổng (`Port`) và sự kiện tích hợp đã khóa trong `contracts.py` từ Pha 1 (`UserQueryPort`, `RbacQueryPort`, `RbacAssignmentPort`, `TeamQueryPort`, `TokenVerifierPort`), đồng thời đăng ký đầy đủ vào hệ thống tiêm phụ thuộc (DI) và gắn lại router lên ứng dụng Gateway chính (`main.py`).
- **FR-005**: Không phân hệ nào trong 4 phân hệ được phép import trực tiếp vào tầng `domain/`, `application/` hoặc `infrastructure/` của phân hệ khác; mọi giao tiếp liên phân hệ PHẢI đi qua `contracts.py` theo đúng thứ tự DAG (`user` $\rightarrow$ `rbac`/`team` $\rightarrow$ `auth`) và vượt qua kiểm tra `tach check`.
- **FR-006**: Hệ thống Worker PHẢI đăng ký các bộ xử lý sự kiện Outbox cho các sự kiện của Pha 3 (`UserRegisteredEvent`, `AccountCreatedEvent`, `PasswordResetRequestedEvent`) đảm bảo tính lũy đẳng (idempotent) và gửi thông báo bất đồng bộ khi tạo tài khoản hoặc yêu cầu đặt lại mật khẩu.
- **FR-007**: Tầng xác thực API Gateway PHẢI hỗ trợ giải mã JWT Bearer Token và `X-API-Key` để tạo đối tượng `AuthPrincipal` bất biến cho các endpoint được bảo vệ, ném lỗi miền chuẩn hóa (`AuthenticationRequiredError`, `ForbiddenError`) khi không hợp lệ hoặc thiếu quyền.
- **FR-008**: Toàn bộ lỗi nghiệp vụ và xác thực trong 4 phân hệ PHẢI dùng hệ thống `DomainError` thống nhất, không ném ngoại lệ HTTP trực tiếp từ tầng ứng dụng hoặc nghiệp vụ.

### Key Entities

- **User (`user`)**: Thực thể định danh cốt lõi đại diện cho thành viên trong hệ thống (mã định danh, họ tên, email, ảnh đại diện, múi giờ, thông tin liên hệ Discord/Zalo, trạng thái hoạt động, thống kê tháng).
- **Role & Permission & ApiKey (`rbac`)**: Mô hình phân quyền gồm vai trò (mã vai trò, tên, danh sách quyền), liên kết người dùng–vai trò và khóa truy cập API tự động (hash khóa, thời hạn, tập quyền).
- **Team (`team`)**: Đơn vị tổ chức nhóm gồm tên nhóm, trưởng nhóm và danh sách thành viên tham gia.
- **AuthAccount / RefreshSession (`auth`)**: Thực thể quản lý thông tin đăng nhập (mật khẩu đã băm, trạng thái khóa/kích hoạt, token đặt lại mật khẩu, phiên Refresh Token) gắn với định danh `user_id`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% các luồng API của `user`, `rbac`, `team`, và `auth` (đăng nhập, làm mới token, xem hồ sơ, đổi/quên mật khẩu, CRUD và import người dùng, quản lý vai trò/API key, quản lý nhóm) hoạt động ổn định và vượt qua toàn bộ bộ kiểm thử tích hợp (integration tests) trên nền Full Async + PostgreSQL thật.
- **SC-002**: Công cụ kiểm tra kiến trúc (`tach check`), kiểm tra tĩnh (`ruff`, `ty`), và bộ kiểm thử kiến trúc đạt 100% xanh (0 vi phạm phụ thuộc chéo, 0 rò rỉ framework vào tầng `domain`/`application` của cả 4 phân hệ).
- **SC-003**: Toàn bộ sự kiện tích hợp của Pha 3 (đăng ký người dùng mới, tạo tài khoản với mật khẩu tạm, yêu cầu đặt lại mật khẩu) được lưu nguyên tử vào Outbox và xử lý thành công qua Worker độc lập mà không thất bại do phụ thuộc đồng bộ hay ngữ cảnh request.
- **SC-004**: 100% yêu cầu thiếu xác thực, token hết hạn, API key bị thu hồi, hoặc thiếu quyền RBAC đều bị chặn tại Gateway với mã phản hồi chuẩn hóa và không làm lộ dữ liệu nhạy cảm trong log hệ thống.

## Assumptions

- Cơ sở dữ liệu PostgreSQL đã ở phiên bản lược đồ sau Pha 1 (`053_violation_bonus_ledgers`) và hạ tầng lõi (`AsyncUnitOfWork`, `Outbox`, `Worker`, `AuthPrincipal`, `DomainError`) đã hoàn tất ở Pha 2.
- Giao diện Web Frontend (React) và Zalo Mini App sẽ được đồng bộ với các thay đổi hợp đồng API v2 (nếu có) ở Pha 7 theo quyết định của lộ trình thác nước.
- Các phân hệ ở Pha 4–6 (`meeting`, `homework`, `duty`, `permission_request`, `violation`, `bonus_point`, `zalo`, `billing`, `expense`, `reminder`, `report`, `chatbot`) vẫn tiếp tục tách khỏi `main.py` trong Pha 3 và sẽ được bật lại lần lượt ở các pha tiếp theo.
- Xác thực qua Zalo Phone trong `auth` (nếu giữ lại) không được phép phụ thuộc ngược lên module `zalo` (Tier 6); nếu cần dữ liệu liên kết Zalo, `auth` sử dụng thông tin liên hệ từ `UserQueryPort` (`user/contracts.py`) hoặc chuẩn hóa luồng phù hợp với DAG.
