# Feature Specification: Khắc phục lỗi đăng nhập không chuyển hướng và tách biệt môi trường Prod/Dev

**Feature Branch**: `074-fix-login-redirect`

**Created**: 2026-11-29

**Status**: Draft

**Input**: User description: "Hiện tại tôi thấy có 1 vấn đề Login, đôi lúc khi mình login đúng tài khoản mật khẩu thì chỉ hiển thị thông báo login thành công nhưng không navigate đến trang chính, vẫn đứng ở trang cũ, hãy check giúp tôi về vấn đề này? Bỏ luôn basename = '/manage' nhé. Cần phân tách ra 2 môi trường prod và dev nữa."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Chuyển hướng đáng tin cậy sau khi đăng nhập thành công (Priority: P1)

Người dùng nhập đúng email và mật khẩu trên trang đăng nhập ở đường dẫn gốc và gửi biểu mẫu. Hệ thống xác thực thông tin, thiết lập phiên đăng nhập hợp lệ, tải đầy đủ hồ sơ người dùng và chỉ hiển thị thông báo đăng nhập thành công khi trạng thái đã xác thực được xác lập và người dùng được chuyển thẳng sang trang chính.

**Why this priority**: Đây là luồng cốt lõi chặn quyền truy cập vào toàn bộ ứng dụng; việc báo thành công giả nhưng giữ người dùng ở lại trang đăng nhập gây nhầm lẫn nghiêm trọng và làm gián đoạn hoàn toàn trải nghiệm sử dụng.

**Independent Test**: Có thể kiểm thử độc lập bằng cách đăng nhập bằng tài khoản hợp lệ ở cả môi trường phát triển (dev) và môi trường vận hành (prod), xác nhận người dùng được chuyển thẳng sang trang chính và giữ được phiên sau khi tải lại trang.

**Acceptance Scenarios**:

1. **Given** người dùng chưa đăng nhập và đang ở trang đăng nhập, **When** người dùng nhập đúng email và mật khẩu và phiên được thiết lập thành công, **Then** hệ thống chuyển hướng người dùng đến trang chính và hiển thị trạng thái đã đăng nhập.
2. **Given** người dùng từng có thông tin phiên cũ hoặc hết hạn từ phạm vi tên miền khác trên cùng trình duyệt, **When** người dùng đăng nhập lại, **Then** phiên mới được áp dụng đúng và không bị che khuất bởi dữ liệu phiên cũ khiến bước xác minh danh tính sau đăng nhập thất bại.

---

### User Story 2 - Thông báo chính xác khi xác minh phiên sau đăng nhập thất bại (Priority: P1)

Khi bước kiểm tra tài khoản hoặc thiết lập phiên đăng nhập không hoàn tất (ví dụ: trình duyệt không lưu được thông tin phiên, kết nối gián đoạn, hoặc máy chủ từ chối phiên vừa cấp), hệ thống không được hiển thị thông báo "Đăng nhập thành công". Hệ thống phải giữ người dùng ở trang đăng nhập và hiển thị thông báo lỗi rõ ràng để người dùng biết nguyên nhân và thử lại.

**Why this priority**: Hiển thị thông báo thành công khi phiên chưa sẵn sàng là nguyên nhân trực tiếp tạo ra trạng thái mâu thuẫn khiến người dùng nghĩ mình đã đăng nhập nhưng vẫn kẹt ở trang cũ.

**Independent Test**: Mô phỏng trường hợp bước gửi thông tin đăng nhập thành công nhưng bước tải hồ sơ người dùng hiện tại thất bại; xác nhận hệ thống không hiện thông báo thành công và hiển thị cảnh báo lỗi phù hợp.

**Acceptance Scenarios**:

1. **Given** người dùng gửi đúng email và mật khẩu nhưng trình duyệt không giữ được thông tin phiên hoặc bước tải hồ sơ người dùng thất bại, **When** quá trình đăng nhập kết thúc, **Then** hệ thống không hiển thị thông báo đăng nhập thành công, hiển thị thông báo lỗi tường minh và giữ trạng thái chưa đăng nhập.
2. **Given** người dùng đang ở trang đăng nhập và chưa xác thực, **When** có yêu cầu nền bị từ chối do chưa có phiên, **Then** hệ thống không làm gián đoạn hoặc xung đột với thao tác đăng nhập đang diễn ra.

---

### User Story 3 - Tách biệt rõ ràng cấu hình hai môi trường Dev và Prod (Priority: P1)

Hệ thống phân tách cấu hình vận hành giữa môi trường phát triển (`dev`) và môi trường sản phẩm (`prod`) để mỗi môi trường có bộ thiết lập riêng cho địa chỉ dịch vụ, tên miền phiên, chính sách bảo mật phiên và cơ sở dữ liệu tương ứng. Cấu hình của môi trường `prod` không được rò rỉ làm hỏng luồng đăng nhập ở `dev` và ngược lại.

**Why this priority**: Việc dùng chung một bộ cấu hình khiến thông số tên miền và bảo mật của `prod` xung đột trực tiếp với môi trường `dev` cục bộ (làm trình duyệt từ chối lưu phiên sau đăng nhập), đồng thời tiềm ẩn rủi ro đóng gói nhầm địa chỉ phát triển vào bản phát hành `prod`.

**Independent Test**: Khởi chạy hệ thống riêng biệt theo hồ sơ `dev` (truy cập cục bộ) và theo hồ sơ `prod` (qua tên miền chính thức); xác nhận cả hai đều đăng nhập, giữ phiên và chuyển hướng vào trang chính bình thường mà không cần sửa tay tệp cấu hình dùng chung.

**Acceptance Scenarios**:

1. **Given** hệ thống đang chạy ở môi trường `dev`, **When** người dùng đăng nhập qua địa chỉ phát triển cục bộ, **Then** thông tin phiên được thiết lập phù hợp với kết nối cục bộ (không bị gắn tên miền sản phẩm hoặc cờ bảo mật chặn kết nối thường) và chuyển hướng vào trang chính thành công.
2. **Given** hệ thống đang chạy ở môi trường `prod`, **When** người dùng đăng nhập qua tên miền chính thức, **Then** thông tin phiên tuân thủ phạm vi tên miền dùng chung và chính sách bảo mật sản phẩm, đồng thời trỏ đúng địa chỉ dịch vụ của môi trường `prod`.

---

### User Story 4 - Thống nhất định tuyến ở đường dẫn gốc và đăng xuất sạch sẽ (Priority: P2)

Loại bỏ hoàn toàn cơ chế tiền tố đường dẫn phụ `/manage` khỏi hệ thống điều hướng web để toàn bộ ứng dụng chạy thống nhất tại đường dẫn gốc `/`. Khi đăng xuất hoặc hết phiên, toàn bộ thông tin phiên cũ trên mọi phạm vi tên miền liên quan đều được dọn sạch và người dùng được đưa về trang đăng nhập tại đường dẫn gốc.

**Why this priority**: Giảm phức tạp định tuyến, tránh lỗi lệch đường dẫn kiểm tra trang đăng nhập và đảm bảo vòng đời đăng nhập - đăng xuất nhất quán.

**Independent Test**: Truy cập trang đăng nhập, trang chính và thực hiện đăng xuất tại đường dẫn gốc; xác nhận mọi điều hướng đều dùng đường dẫn gốc và không còn phụ thuộc tiền tố `/manage`.

**Acceptance Scenarios**:

1. **Given** người dùng đã đăng nhập, **When** phiên hết hạn hoặc người dùng đăng xuất, **Then** dữ liệu phiên được xóa sạch ở mọi phạm vi tên miền áp dụng và người dùng được đưa về trang đăng nhập tại đường dẫn gốc.

### Edge Cases

- Người dùng mở trang đăng nhập khi trình duyệt vẫn còn lưu thông tin phiên cũ ở phạm vi tên miền cụ thể song song với phạm vi tên miền cha của `prod`.
- Nhà phát triển khởi chạy môi trường `dev` trên máy cá nhân trong khi trên máy cũng tồn tại cấu hình dành cho `prod`.
- Đóng gói hoặc triển khai môi trường `prod` mà tệp cấu hình mặc định vẫn chứa thông số trỏ về máy cục bộ.
- Có tác vụ nền hoặc kiểm tra trạng thái chạy đồng thời với thời điểm người dùng nhấn đăng nhập khiến luồng làm mới phiên chạy chồng chéo với luồng đăng nhập.
- Người dùng truy cập lại các đường dẫn cũ từng có tiền tố `/manage` (cần xử lý gọn hoặc chuyển về đường dẫn chuẩn nếu cần thiết, không duy trì định tuyến song song).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST chỉ coi quá trình đăng nhập là thành công sau khi cả bước xác thực tài khoản lẫn bước nạp hồ sơ người dùng hiện tại đều hoàn tất thành công.
- **FR-002**: Hệ thống MUST NOT hiển thị thông báo đăng nhập thành công nếu trạng thái người dùng đã xác thực chưa được thiết lập thành công.
- **FR-003**: Khi bước nạp hồ sơ hoặc xác minh phiên sau đăng nhập thất bại, hệ thống MUST hiển thị thông báo lỗi rõ ràng cho người dùng và giữ nguyên trạng thái chưa đăng nhập.
- **FR-004**: Sau khi đăng nhập hoàn tất thành công, hệ thống MUST chuyển hướng người dùng đến trang chính tại đường dẫn gốc một cách nhất quán.
- **FR-005**: Hệ thống MUST loại bỏ hoàn toàn cấu hình và logic rẽ nhánh theo tiền tố `/manage` ở cả phần định tuyến giao diện, gọi dịch vụ và cổng định tuyến web, thống nhất vận hành tại đường dẫn gốc `/`.
- **FR-006**: Hệ thống MUST phân tách rõ ràng cấu hình và quy trình khởi chạy cho hai môi trường `dev` và `prod` (bao gồm địa chỉ dịch vụ, tên miền phiên, chính sách bảo mật phiên và kết nối dữ liệu).
- **FR-007**: Ở môi trường `dev`, hệ thống MUST tự động vô hiệu hóa phạm vi tên miền phiên dùng chung của `prod` và các cờ bảo mật không tương thích với kết nối cục bộ trừ khi được cấu hình tường minh riêng cho `dev`.
- **FR-008**: Ở môi trường `prod`, hệ thống MUST đảm bảo dữ liệu phiên tuân thủ phạm vi tên miền và yêu cầu kết nối an toàn của sản phẩm, đồng thời không dùng nhầm địa chỉ dịch vụ cục bộ của `dev`.
- **FR-009**: Khi đăng nhập mới hoặc đăng xuất, hệ thống MUST xử lý sạch thông tin phiên cũ trên cả phạm vi tên miền cụ thể lẫn tên miền cha đã cấu hình để tránh xung đột token trùng tên.
- **FR-010**: Hệ thống MUST không kích hoạt các yêu cầu nền cần xác thực và không chạy luồng làm mới phiên / chuyển hướng hết hạn phiên khi người dùng chưa đăng nhập trên trang đăng nhập.

### Key Entities *(include if feature involves data)*

- **Hồ sơ môi trường (Environment Profile)**: Tập hợp cấu hình tách biệt cho `dev` và `prod`, xác định chế độ vận hành, địa chỉ giao tiếp dịch vụ, phạm vi tên miền phiên và mức độ bảo mật kết nối.
- **Phiên xác thực (Authentication Session)**: Trạng thái đã xác minh danh tính của người dùng giữa trình duyệt và hệ thống, gắn với phạm vi tên miền và quy tắc bảo mật của từng môi trường.
- **Hồ sơ người dùng hiện tại (Current User Profile)**: Thông tin định danh, vai trò và quyền hạn được nạp sau khi phiên có hiệu lực để cho phép truy cập trang chính.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% lượt đăng nhập hợp lệ trên cả môi trường `dev` và `prod` đều chuyển hướng người dùng đến trang chính trong vòng dưới 2 giây mà không cần tải lại trang thủ công.
- **SC-002**: 0% trường hợp xảy ra tình trạng hiển thị thông báo "Đăng nhập thành công" nhưng người dùng vẫn bị giữ lại ở trang đăng nhập.
- **SC-003**: 100% trường hợp lỗi thiết lập phiên hoặc lỗi tải hồ sơ sau khi gửi đúng mật khẩu đều hiển thị thông báo lỗi tường minh cho người dùng.
- **SC-004**: Chuyển đổi qua lại giữa khởi chạy `dev` và triển khai `prod` không cần chỉnh sửa thủ công tên miền phiên hay địa chỉ dịch vụ trong mã nguồn, và 0% cấu hình `dev` bị lọt sang bản dựng `prod`.
- **SC-005**: Toàn bộ luồng điều hướng đăng nhập, trang chính và đăng xuất hoạt động hoàn toàn trên đường dẫn gốc `/` với 0 tham chiếu phụ thuộc tiền tố `/manage`.

## Assumptions

- Ứng dụng web chỉ phục vụ tại đường dẫn gốc `/` (không còn yêu cầu chạy dưới đường dẫn con `/manage`).
- Hệ thống có hai môi trường chính là `dev` (phát triển cục bộ / thử nghiệm) và `prod` (triển khai vận hành qua tên miền chính thức với HTTPS).
- Ứng dụng Zalo Mini App không bị ảnh hưởng bởi việc bỏ tiền tố `/manage` trên web và vẫn giữ nguyên cơ chế xác thực riêng hiện có.
