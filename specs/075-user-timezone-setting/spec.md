# Feature Specification: Cài đặt Múi giờ Người dùng (User Timezone Setting)

**Feature Branch**: `075-user-timezone-setting`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Tôi muốn thêm 1 chức năng người dùng có thể đặt múi giờ của mình trong setting ( mặc định là +7 giờ việt nam khi database không lưu ). Lưu ý: có thể tái cấu trúc BE nếu kiến trúc hiện tại chưa chuẩn; khi migrate DB cấp giá trị mặc định để cột không bị NULL; ở tầng Domain giữ nguyên tính chặt chẽ, không gán giá trị mặc định múi giờ."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Thiết lập và cập nhật múi giờ cá nhân trong Cài đặt (Priority: P1)

Người dùng truy cập trang Cài đặt cá nhân (Settings), xem múi giờ hiện tại đang áp dụng cho tài khoản của mình và chọn một múi giờ mới phù hợp với vị trí địa lý hiện tại (ví dụ: UTC+7 Việt Nam, UTC+9 Nhật Bản, UTC-5 Bờ Đông Hoa Kỳ, v.v.), sau đó lưu lại. Mọi tài khoản hiện có hoặc tạo mới khi chưa chỉ định múi giờ đều được khởi tạo sẵn giá trị mặc định là UTC+7 (giờ Việt Nam) ở tầng lưu trữ, đảm bảo không tồn tại trạng thái rỗng.

**Why this priority**: Đây là chức năng cốt lõi cho phép người dùng khai báo và lưu trữ tùy chọn múi giờ cá nhân, làm nền tảng cho mọi tính năng hiển thị và thông báo theo múi giờ.

**Independent Test**: Có thể kiểm thử độc lập bằng cách mở trang Cài đặt với một tài khoản chưa có cấu hình múi giờ (xác nhận hiển thị mặc định UTC+7 Việt Nam), chọn một múi giờ khác, lưu lại, tải lại trang và xác nhận múi giờ mới vẫn được giữ nguyên.

**Acceptance Scenarios**:

1. **Given** tài khoản người dùng mới được tạo hoặc đã tồn tại trước khi có tính năng này (được khởi tạo mặc định giờ Việt Nam), **When** người dùng mở trang Cài đặt, **Then** hệ thống hiển thị múi giờ đang áp dụng là giờ Việt Nam (UTC+7 / `Asia/Ho_Chi_Minh`).
2. **Given** người dùng đang ở trang Cài đặt, **When** người dùng chọn một múi giờ hợp lệ khác (ví dụ: `Asia/Tokyo` UTC+9) và nhấn Lưu, **Then** hệ thống lưu thành công tùy chọn mới, thông báo cập nhật thành công và hiển thị múi giờ mới ở các lần truy cập sau.
3. **Given** người dùng gửi yêu cầu cập nhật với một giá trị múi giờ không hợp lệ hoặc không được hệ thống hỗ trợ, **When** hệ thống xử lý yêu cầu, **Then** hệ thống từ chối lưu và trả về thông báo lỗi rõ ràng, giữ nguyên múi giờ trước đó.

---

### User Story 2 - Nhận thông báo và nhắc nhở đúng theo múi giờ cá nhân (Priority: P2)

Khi hệ thống gửi thông báo hoặc nhắc nhở cá nhân (ví dụ: nhắc lịch họp sắp tới, nhắc hạn nộp bài tập, nhắc lịch trực nhật, thông báo duyệt đơn từ) qua các kênh như thông báo trong ứng dụng, Zalo hoặc Discord, mọi mốc thời gian xuất hiện trong nội dung thông báo được quy đổi sang múi giờ cá nhân của người nhận (mặc định UTC+7 nếu người nhận chưa thiết lập).

**Why this priority**: Người dùng ở múi giờ khác Việt Nam thường bị nhầm lẫn giờ họp hoặc hạn chót nếu tin nhắn thông báo vẫn ghi cố định theo giờ Việt Nam.

**Independent Test**: Có thể kiểm thử độc lập bằng cách đặt múi giờ của một tài khoản sang múi giờ khác UTC+7 (ví dụ UTC+9), kích hoạt một thông báo có chứa mốc thời gian (như lịch họp hoặc hạn bài tập) và kiểm tra thời gian hiển thị trong nội dung thông báo khớp với múi giờ UTC+9 của người nhận.

**Acceptance Scenarios**:

1. **Given** người dùng A đặt múi giờ là UTC+9 và người dùng B giữ mặc định UTC+7, **When** hệ thống gửi thông báo về một cuộc họp diễn ra lúc 08:00 UTC, **Then** thông báo gửi cho A hiển thị 17:00 (UTC+9) và thông báo gửi cho B hiển thị 15:00 (UTC+7).
2. **Given** người dùng chưa cấu hình múi giờ, **When** hệ thống tạo nội dung thông báo có chứa thời gian, **Then** hệ thống tự động định dạng thời gian theo múi giờ mặc định UTC+7 (Việt Nam).

---

### User Story 3 - Nhập liệu và tra cứu dữ liệu theo ngày/giờ chính xác theo múi giờ người dùng (Priority: P3)

Khi người dùng thực hiện các thao tác có yếu tố ngày/giờ không kèm thông tin múi giờ rõ ràng (ví dụ: lọc danh sách theo ngày, xem thống kê "hôm nay" hoặc "tháng này" theo ngữ cảnh cá nhân, hoặc gửi mốc thời gian dạng ngày/giờ địa phương), hệ thống hiểu đúng ngữ cảnh múi giờ của người dùng đó thay vì mặc định cứng giờ Việt Nam cho tất cả mọi người.

**Why this priority**: Đảm bảo tính nhất quán giữa những gì người dùng nhìn thấy trên màn hình và kết quả lọc/truy vấn dữ liệu khi người dùng ở múi giờ khác.

**Independent Test**: Có thể kiểm thử độc lập bằng cách đặt tài khoản ở múi giờ khác vào thời điểm giao ngày (khi ngày ở Việt Nam và ngày ở múi giờ của người dùng khác nhau) và kiểm tra các màn hình xem dữ liệu "hôm nay" hoặc bộ lọc theo ngày trả về đúng ngày theo múi giờ người dùng.

**Acceptance Scenarios**:

1. **Given** người dùng đang đặt múi giờ là UTC-5 và thời điểm hiện tại là 22:00 ngày 01/12 theo UTC-5 (tức 10:00 ngày 02/12 theo UTC+7), **When** người dùng tra cứu dữ liệu mặc định cho "ngày hôm nay", **Then** hệ thống xác định "ngày hôm nay" của người dùng là 01/12.

---

### Edge Cases

- **Tài khoản cũ khi nâng cấp hệ thống**: Tất cả tài khoản đã tồn tại trước khi có tính năng này phải được gán sẵn giá trị múi giờ Việt Nam (UTC+7 / `Asia/Ho_Chi_Minh`) ngay khi nâng cấp dữ liệu, không để trống (NULL) và không dựa vào logic fallback ngầm ở nghiệp vụ.
- **Múi giờ có quy ước giờ mùa hè (DST)**: Với các múi giờ như `America/New_York` hoặc `Europe/London`, độ lệch giờ so với UTC thay đổi theo mùa; hệ thống phải tính toán theo định danh múi giờ chuẩn (IANA) chứ không lưu cứng một số bù giờ cố định (như `+7` hay `-5`) để tránh lệch 1 giờ khi chuyển mùa.
- **Người dùng đặt lại về mặc định**: Người dùng có thể đổi từ múi giờ khác quay trở lại giờ Việt Nam (UTC+7) bất kỳ lúc nào.
- **Định dạng đầu vào không hợp lệ**: Nếu có yêu cầu gửi lên mã múi giờ sai chính tả hoặc không tồn tại, hệ thống phải từ chối thay vì âm thầm fallback làm người dùng hiểu nhầm đã lưu thành công.
- **Tác vụ định kỳ toàn hệ thống vs. ngữ cảnh cá nhân**: Các công việc quét định kỳ toàn tổ chức (ví dụ: tổng kết tháng, nhắc lịch chung theo quy định phòng/nhóm tại Việt Nam) vẫn vận hành theo múi giờ chuẩn của tổ chức (UTC+7), tách biệt với múi giờ hiển thị/thông báo cá nhân của từng thành viên.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST cho phép người dùng xem và cập nhật tùy chọn múi giờ cá nhân trong phần Cài đặt tài khoản.
- **FR-002**: Hệ thống MUST đảm bảo mọi tài khoản người dùng luôn có một giá trị múi giờ hợp lệ (không rỗng); các tài khoản hiện có khi nâng cấp hệ thống và tài khoản tạo mới chưa chỉ định múi giờ sẽ được khởi tạo mặc định là giờ Việt Nam (UTC+7 / `Asia/Ho_Chi_Minh`).
- **FR-003**: Hệ thống MUST lưu trữ và xác thực múi giờ theo chuẩn định danh múi giờ quốc tế (IANA Time Zone, ví dụ: `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, `America/New_York`) để hỗ trợ chính xác cả các múi giờ có thay đổi giờ mùa hè (DST).
- **FR-004**: Hệ thống MUST từ chối lưu và trả về lỗi rõ ràng nếu giá trị múi giờ người dùng cung cấp không hợp lệ.
- **FR-005**: Hệ thống MUST tiếp tục lưu trữ và xử lý mọi mốc thời gian nghiệp vụ cốt lõi theo chuẩn thời gian thống nhất (UTC), chỉ thực hiện quy đổi sang múi giờ người dùng tại lớp hiển thị, lớp định dạng thông báo cá nhân hoặc khi diễn giải dữ liệu ngày/giờ đầu vào không kèm múi giờ từ người dùng đó.
- **FR-006**: Hệ thống MUST quy đổi các mốc thời gian trong nội dung thông báo và nhắc nhở gửi riêng cho từng người dùng sang múi giờ của người nhận (hoặc UTC+7 nếu chưa cấu hình).
- **FR-007**: Hệ thống MUST cung cấp thông tin múi giờ hiện tại (hoặc mặc định UTC+7) trong dữ liệu hồ sơ/phiên đăng nhập của người dùng để giao diện người dùng hiển thị đồng bộ.

### Key Entities *(include if feature involves data)*

- **User (Người dùng)**: Thực thể tài khoản người dùng, bổ sung thuộc tính bắt buộc (không rỗng) lưu tùy chọn múi giờ cá nhân theo chuẩn IANA.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% tài khoản hiện có chưa lưu múi giờ trong cơ sở dữ liệu đều hoạt động bình thường với múi giờ mặc định UTC+7 mà không cần thao tác thiết lập lại từ người dùng.
- **SC-002**: Người dùng có thể tìm và lưu thay đổi múi giờ trong phần Cài đặt trong vòng dưới 30 giây, và thay đổi có hiệu lực ngay lập tức cho các lần tải trang và thông báo tiếp theo.
- **SC-003**: 100% thông báo cá nhân có chứa mốc thời gian hiển thị đúng giờ địa phương tương ứng với múi giờ đã cấu hình của người nhận (sai số 0 phút, bao gồm cả các múi giờ áp dụng DST).
- **SC-004**: Không phát sinh sai lệch dữ liệu thời gian khi hai người dùng ở hai múi giờ khác nhau cùng tương tác trên cùng một cuộc họp, bài tập hoặc đơn từ.

## Assumptions

- Giao diện Cài đặt cá nhân hiện có sẽ được mở rộng thêm một mục chọn múi giờ (danh sách múi giờ phổ biến hoặc toàn bộ múi giờ chuẩn kèm nhãn UTC offset để người dùng dễ nhận biết).
- Quy định chung của tổ chức (như khung giờ trực nhật mặc định 22:00 của tổ chức, lịch chạy tổng kết cuối ngày/cuối tháng cấp hệ thống) vẫn giữ theo múi giờ của tổ chức (UTC+7 / `Asia/Ho_Chi_Minh`) trừ khi có yêu cầu mở rộng riêng cho từng người dùng.
- Các mốc thời gian do người dùng nhập từ giao diện web/mobile có kèm thông tin múi giờ chuẩn (ISO 8601 có offset hoặc `Z`) sẽ luôn được ưu tiên tôn trọng offset đi kèm; múi giờ cá nhân chỉ dùng để diễn giải các chuỗi ngày/giờ thuần (không có offset) hoặc làm múi giờ hiển thị/thông báo.
