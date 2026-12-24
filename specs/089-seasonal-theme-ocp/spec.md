# Feature Specification: Tái cấu trúc giao diện theo mùa hướng mở rộng (OCP Slot & Registry)

**Feature Branch**: `089-seasonal-theme-ocp`

**Created**: 2026-12-24

**Status**: Approved for Planning

**Input**: User description: "Chuẩn hóa kiến trúc Slot + Registry cho tính năng giao diện theo mùa (seasonal-theme), xử lý toàn bộ 5 điểm review từ PR #50 (khôi phục favicon/icon PWA mặc định, tải theo nhu cầu khi vào mùa, chuẩn hóa pattern trạng thái dùng chung, gỡ ảnh chụp kiểm thử khỏi nhánh làm việc, không sửa ngoài phạm vi), và giữ nguyên giao diện Giáng sinh 'Thị trấn Bắc Cực' hiện tại làm gói chủ đề đầu tiên."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Kiến trúc mở rộng đa mùa lễ & tải theo nhu cầu (Priority: P1)

Đội ngũ phát triển có thể bổ sung thêm các chủ đề mùa lễ mới trong tương lai (như Tết Nguyên Đán theo âm lịch, Trung Thu, Quốc khánh 2/9) bằng cách tạo gói chủ đề mới và đăng ký vào danh sách chủ đề, mà không cần chỉnh sửa bất kỳ màn hình nghiệp vụ nào. Đồng thời, người dùng truy cập ứng dụng ngoài mùa lễ (11 tháng trong năm) hoặc khi chủ đề bị tắt sẽ không phải tải bất kỳ tài nguyên đồ họa, hoạt ảnh hay định dạng giao diện nào của mùa lễ, và luôn thấy biểu tượng mặc định của DUT AI ngay từ khoảnh khắc đầu tiên.

**Why this priority**: Đây là mục tiêu cốt lõi của đợt thiết kế lại — loại bỏ vi phạm nguyên tắc mở rộng/đóng (OCP) từ PR #50, giảm tải tài nguyên thừa cho đa số thời gian trong năm, và tránh nháy biểu tượng Noel sai mùa.

**Independent Test**: Đặt thời gian hệ thống ngoài cửa sổ lễ hội (ví dụ 15/06/2026) hoặc cấu hình tắt chủ đề; mở trang đăng nhập và trang tổng quan rồi xác nhận không có tài nguyên của gói Giáng sinh nào được tải, không có thành phần Noel nào xuất hiện, và biểu tượng tab trình duyệt vẫn là logo gốc ngay từ lúc tải trang đầu tiên. Kiểm tra các màn hình chính không chứa logic hay tham chiếu đặc thù đến Giáng sinh.

**Acceptance Scenarios**:

1. **Given** ngày hiện tại theo múi giờ Việt Nam nằm ngoài khung giờ của mọi chủ đề đã đăng ký (hoặc cấu hình tắt chủ đề), **When** người dùng mở ứng dụng, **Then** trình duyệt không tải tài nguyên giao diện/định dạng của gói Giáng sinh, không hiển thị vật trang trí nào, và giữ nguyên logo gốc trên thanh tiêu đề, trang đăng nhập, thẻ trạng thái và tab trình duyệt.
2. **Given** có nhiều chủ đề được đăng ký cùng khớp một ngày ở chế độ tự động, **When** ứng dụng xác định chủ đề hiển thị, **Then** hệ thống tự chọn chủ đề có độ ưu tiên cao nhất (nếu bằng nhau thì chọn chủ đề đăng ký trước) mà không cần sửa đổi mã các màn hình nghiệp vụ.
3. **Given** cấu hình ép bật một chủ đề theo mã định danh không tồn tại hoặc giá trị không hợp lệ, **When** ứng dụng khởi động, **Then** giá trị không hợp lệ tự quay về chế độ tự động theo lịch (nếu không tìm thấy chủ đề ép bật thì hiển thị giao diện mặc định an toàn, không lỗi trang).
4. **Given** ứng dụng đang tải gói chủ đề theo nhu cầu mà kết nối mạng tạm gián đoạn, **When** việc tải thất bại, **Then** ứng dụng vẫn hoạt động bình thường với giao diện mặc định và không sập hay che mất nội dung nghiệp vụ.

---

### User Story 2 - Bảo toàn trọn vẹn trải nghiệm Giáng sinh "Thị trấn Bắc Cực" (Priority: P1)

Người dùng truy cập Web/PWA trong mùa Giáng sinh (01/12–02/01 theo múi giờ Việt Nam) hoặc khi hệ thống ép bật chủ đề Giáng sinh vẫn nhận được đầy đủ trải nghiệm "Thị trấn Bắc Cực ở 4 Góc" giống hệt trước khi tái cấu trúc: logo robot Noel, biểu tượng tab Noel động, tuyết & hộp quà rơi nhẹ, đèn dây nhấp nháy & xe trượt tuần lộc trên thanh tiêu đề, thẻ căn nhà gỗ kèm đếm ngược Giáng sinh ở sidebar, nhãn lời chúc ở trang chủ, tuần lộc ló đầu ở thẻ tổng kết tháng, vòng nguyệt quế & góc đông tuyết kèm nhãn chúc mừng ở trang đăng nhập, và người tuyết vẫy tay cùng mũ Noel bên nút trợ lý ảo.

**Why this priority**: Việc tái cấu trúc tuyệt đối không được làm mất hay suy giảm bất kỳ tính năng, hình ảnh hay tương tác nào người dùng vừa duyệt trong PR #50.

**Independent Test**: Đặt thời gian vào các mốc 23/12, 24/12, 25/12, 28/12 (giờ Việt Nam) hoặc ép bật `christmas`; kiểm tra đầy đủ thành phần trang trí, đếm ngược, nút chuyển đổi 3 chế độ hiệu ứng nền (`full` / `header` / `off`), miễn trừ trang điều khiển robot, tôn trọng cài đặt giảm chuyển động của hệ điều hành, và khả năng đọc lại tùy chọn cũ người dùng từng lưu.

**Acceptance Scenarios**:

1. **Given** ngày hiện tại theo giờ Việt Nam nằm trong 01/12–02/01 (hoặc cấu hình ép bật `christmas`), **When** gói chủ đề hoàn tất tải, **Then** toàn bộ vật trang trí, đếm ngược đúng mốc (`Còn N ngày tới Noel`, `Đêm Giáng sinh an lành`, `Chúc mừng Giáng sinh!`, `Chúc mừng năm mới!`), biểu tượng tab Noel, và nhãn chúc mừng trên trang đăng nhập hiển thị đầy đủ và mượt mà.
2. **Given** người dùng từng lưu chế độ tuyết ở phiên bản trước, **When** mở ứng dụng phiên bản mới, **Then** hệ thống đọc lại đúng chế độ đã lưu; ở lần người dùng bấm đổi chế độ tiếp theo, lựa chọn được lưu vào khóa cấu hình mới dùng chung cho mọi mùa.
3. **Given** người dùng đang ở khu vực điều khiển robot hoặc bật chế độ giảm chuyển động của hệ điều hành, **When** trang hiển thị, **Then** lớp hiệu ứng nền toàn trang bị tắt để không cản trở thao tác hay gây khó chịu thị giác.
4. **Given** thẻ tổng kết tháng trên trang chủ đang hiển thị khi gói chủ đề tải xong, **When** vật trang trí tuần lộc gắn vào, **Then** nội dung thẻ tổng kết không bị tải lại hay mất trạng thái hiển thị.
5. **Given** màn hình điện thoại hẹp (`375×812`), **When** người dùng mở trang tổng quan trong mùa lễ, **Then** nút chuyển đổi chế độ hiệu ứng trên thanh tiêu đề không chồng lấp với tiêu đề ứng dụng.

---

### User Story 3 - Chuẩn hóa chất lượng dự án & giữ lịch sử kho mã gọn nhẹ (Priority: P2)

Thành viên cài đặt ứng dụng PWA lên thiết bị sẽ luôn nhận biểu tượng gốc của DUT AI quanh năm thay vì bị kẹt biểu tượng Noel. Kho mã nguồn nhánh chính không chứa ảnh chụp kiểm thử dư thừa, không có chỉ thị tắt cảnh báo kiểm tra mã trong module chủ đề, và có đầy đủ kiểm thử tự động chứng minh cả hành vi trong mùa lẫn ngoài mùa.

**Why this priority**: Hoàn tất trọn vẹn các điểm còn tồn đọng từ buổi review PR #50 để mã nguồn đạt chuẩn dài hạn và dễ bảo trì cho toàn đội.

**Independent Test**: Kiểm tra biểu tượng cài đặt PWA khớp bản gốc và không còn thư mục sao lưu tạm; kiểm tra 3 ảnh chụp kiểm thử cũ không còn trên nhánh làm việc; chạy kiểm tra chất lượng mã, bản dựng production (tách gói chủ đề riêng) và toàn bộ bài kiểm thử tự động đầu cuối.

**Acceptance Scenarios**:

1. **Given** ứng dụng được cài đặt dưới dạng PWA hoặc mở khi chưa tải kịch bản ứng dụng, **When** người dùng nhìn biểu tượng tab trình duyệt và biểu tượng màn hình chính, **Then** cả hai đều là biểu tượng gốc DUT AI quanh năm (không còn bị ghi đè bằng biểu tượng Noel).
2. **Given** nhánh mã nguồn được kiểm tra sau khi tái cấu trúc, **When** rà soát cấu trúc và chất lượng mã, **Then** không còn ảnh chụp kiểm thử cũ trong thư mục đặc tả trước đó, không còn chỉ thị tắt quy tắc kiểm tra mã trong module chủ đề, và bản dựng chính không chứa mã nguồn hay định dạng của chủ đề Giáng sinh.
3. **Given** đội phát triển chạy bộ kiểm thử tự động, **When** hoàn tất các kịch bản trong mùa, ngoài mùa, tương thích ngược tùy chọn cũ và miễn trừ trang robot, **Then** tất cả kịch bản đều vượt qua thành công.

---

### Edge Cases

- Người dùng mở ứng dụng lúc 23:59 ngày 02/01 chuyển sang 00:00 ngày 03/01 theo giờ Việt Nam (hoặc quay lại tab sau khi máy ngủ) → hệ thống tự cập nhật ngày lịch, gỡ giao diện mùa lễ và khôi phục biểu tượng tab gốc.
- Người dùng chuyển từ chế độ `auto` sang chủ đề khác hoặc tải lại trang khi gói chủ đề đã nằm trong bộ nhớ đệm → không gọi tải trùng lặp và không nháy lại giao diện của chủ đề cũ.
- Trình duyệt ở chế độ riêng tư chặn quyền ghi/đọc bộ nhớ cục bộ → ứng dụng không báo lỗi, vẫn dùng giá trị mặc định theo cài đặt giảm chuyển động.
- Người dùng ép bật một chủ đề không có hiệu ứng nền (`supportsAmbientEffect = false`) → nút bật/tắt hiệu ứng trên thanh tiêu đề tự động ẩn đi.
- Thẻ thông báo hoặc biểu tượng trang trí ở góc đang tải chậm trong mùa lễ → các thành phần nghiệp vụ cốt lõi (đăng nhập, thanh điều hướng, thẻ trạng thái, nút trợ lý ảo, thẻ tổng kết tháng) vẫn hiển thị tức thì và thao tác được ngay.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST cho phép đăng ký nhiều chủ đề mùa lễ qua một danh mục trung tâm nhẹ, trong đó mỗi chủ đề tự định nghĩa mã định danh, tên hiển thị, độ ưu tiên, biểu tượng tab riêng, khả năng hỗ trợ hiệu ứng nền, quy tắc xác định thời gian hiệu lực theo ngày lịch Việt Nam, và hàm nạp tài nguyên theo nhu cầu.
- **FR-002**: Hệ thống MUST tách biệt hoàn toàn 6 điểm tích hợp cốt lõi (khung ứng dụng, thanh tiêu đề, sidebar trang tổng quan, trang chủ, trang đăng nhập, nút trợ lý ảo) khỏi mọi tên gọi, điều kiện và logic đặc thù của từng mùa lễ; mọi màn hình nghiệp vụ chỉ gọi các vị trí gắn (slot) trung lập theo ngữ nghĩa.
- **FR-003**: Hệ thống MUST chỉ tải mã giao diện, đồ họa và định dạng hiển thị của một chủ đề khi chủ đề đó thực sự được kích hoạt; ngoài mùa hoặc khi tắt chủ đề, 0 byte tài nguyên chủ đề được tải xuống trình duyệt và không có dấu vết của chủ đề trong gói ứng dụng chính.
- **FR-004**: Khi nhiều chủ đề cùng có hiệu lực trong cùng một ngày ở chế độ tự động, hệ thống MUST chọn chủ đề có độ ưu tiên cao nhất; nếu bằng nhau, ưu tiên chủ đề đăng ký trước.
- **FR-005**: Hệ thống MUST hỗ trợ cấu hình môi trường `auto`, `off`, hoặc `<mã_chủ_đề>` đã đăng ký; giá trị thiếu hoặc không hợp lệ MUST tự quay về `auto`. Nếu tải gói chủ đề thất bại, ứng dụng MUST tiếp tục hiển thị giao diện mặc định an toàn.
- **FR-006**: Hệ thống MUST sử dụng biểu tượng tab gốc và bộ biểu tượng cài đặt ứng dụng PWA gốc của DUT AI làm mặc định quanh năm, chỉ đổi biểu tượng tab trình duyệt động khi có chủ đề đang hoạt động và tự khôi phục về mặc định khi chủ đề ngừng hoạt động.
- **FR-007**: Hệ thống MUST bảo toàn đầy đủ trải nghiệm Giáng sinh "Thị trấn Bắc Cực" hiện tại (logo, hiệu ứng tuyết/quà rơi, đèn dây & xe trượt, căn nhà gỗ đếm ngược, lời chúc trang chủ, tuần lộc thẻ tổng kết, vòng nguyệt quế/góc đông/nhãn chúc mừng trang đăng nhập, người tuyết & mũ Noel cạnh nút trợ lý ảo) như gói chủ đề đầu tiên, đồng thời đồng bộ năm hiển thị trên nhãn lời chúc theo đồng hồ trung tâm.
- **FR-008**: Hệ thống MUST lưu tùy chọn chế độ hiệu ứng nền (`full` / `header` / `off`) dưới khóa lưu trữ trung lập mới dùng chung cho mọi mùa lễ, đồng thời hỗ trợ đọc fallback từ khóa cũ của Giáng sinh để không làm mất tùy chọn người dùng đã chọn trước đây.
- **FR-009**: Hệ thống MUST giữ nguyên hành vi tắt hiệu ứng nền toàn trang tại khu vực điều khiển robot, tôn trọng cài đặt giảm chuyển động của thiết bị, và đảm bảo an toàn khi bộ nhớ cục bộ bị hạn chế.
- **FR-010**: Hệ thống MUST giữ các nội dung nghiệp vụ bên trong vị trí trang trí thẻ (như thẻ tổng kết tháng) ổn định, không bị khởi tạo lại khi gói chủ đề tải xong.
- **FR-011**: Module chủ đề MUST tách biệt phần khai báo ngữ cảnh/truy cập trạng thái khỏi thành phần cung cấp trạng thái theo chuẩn hiện hành của dự án để không cần tắt bất kỳ quy tắc kiểm tra mã nào.
- **FR-012**: Kho mã nguồn MUST gỡ bỏ các ảnh chụp kiểm thử dư thừa của đặc tả Giáng sinh cũ khỏi nhánh làm việc hiện tại và không chứa thay đổi ngoài phạm vi đối với các tệp không liên quan.

### Key Entities

- **Ngày lịch Việt Nam (`VietnamCalendarDate`)**: Năm, tháng, ngày được quy chiếu theo múi giờ `Asia/Ho_Chi_Minh`, làm đầu vào chuẩn cho mọi chủ đề tự xác định hiệu lực và đếm ngược.
- **Chế độ hiệu ứng nền (`AmbientEffectMode`)**: Một trong ba mức `full` (toàn trang nhẹ), `header` (chỉ trong thanh tiêu đề), `off` (tắt).
- **Mô tả chủ đề (`SeasonalThemeDescriptor`)**: Siêu dữ liệu nhẹ nạp sẵn của một mùa lễ (mã định danh, tên, độ ưu tiên, cấu hình biểu tượng tab, cờ hỗ trợ hiệu ứng nền, hàm kiểm tra hiệu lực, hàm nạp gói tài nguyên theo nhu cầu).
- **Gói tài nguyên chủ đề (`SeasonalThemeBundle`)**: Tập hợp các thành phần giao diện tùy chọn đi kèm định dạng riêng, chỉ được tải khi chủ đề được kích hoạt và lưu đệm theo mã chủ đề trong phiên làm việc.
- **Trạng thái chủ đề (`SeasonalThemeState`)**: Thông tin runtime gồm giá trị cấu hình, chủ đề đang hoạt động, bộ thành phần đã nạp, trạng thái hoàn tất nạp, ngày lịch Việt Nam hiện tại, chế độ hiệu ứng nền, cài đặt giảm chuyển động và các thao tác thay đổi chế độ hiệu ứng.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 0 tham chiếu đặc thù mùa lễ (tên mùa, cờ kiểm tra mùa cụ thể, văn bản chúc mừng cứng) còn tồn tại trong 6 màn hình/khung giao diện cốt lõi và điểm xuất công khai của module chủ đề.
- **SC-002**: 0 yêu cầu tải mã/định dạng chủ đề Giáng sinh phát sinh khi người dùng mở ứng dụng ngoài mùa lễ (hoặc khi tắt chủ đề), và gói ứng dụng chính sau khi dựng production không chứa các thành phần hay hoạt ảnh của chủ đề Giáng sinh.
- **SC-003**: Toàn bộ định dạng và thành phần của chủ đề Giáng sinh được gom gọn vào 1 gói tài nguyên tải chậm riêng biệt (1 phần mã + 1 phần kiểu dáng) khi vào mùa, không phát sinh tải rời rạc hàng chục phần nhỏ.
- **SC-004**: 100% biểu tượng tab mặc định và biểu tượng PWA gốc được khôi phục khớp nguyên bản trước PR #50; 0 tệp ảnh chụp kiểm thử còn nằm trên nhánh làm việc hiện tại.
- **SC-005**: 0 cảnh báo/lỗi kiểm tra mã và 0 chỉ thị tắt quy tắc kiểm tra trong toàn bộ module chủ đề; 100% kịch bản kiểm thử tự động (trong mùa, ngoài mùa, tương thích ngược tùy chọn cũ, miễn trừ robot, màn hình hẹp) đều vượt qua.
- **SC-006**: Thêm một chủ đề mùa lễ mới trong tương lai chỉ cần tạo thư mục chủ đề mới và bổ sung 1 dòng đăng ký vào danh mục — 0 tệp màn hình nghiệp vụ nào cần chỉnh sửa.

## Assumptions

- Giao diện Giáng sinh "Thị trấn Bắc Cực" hiện tại trên `main` (đã hợp nhất qua PR #50/#51) là chuẩn hành vi và thẩm mỹ cần bảo toàn nguyên vẹn.
- Các liên kết ảnh kiểm thử trong phần mô tả của PR #50 và PR #51 trỏ tới mã commit cố định cũ nên việc gỡ ảnh khỏi nhánh làm việc hiện tại không làm hỏng lịch sử hiển thị PR cũ.
- Kho mã nguồn được giữ nguyên lịch sử (không viết lại lịch sử commit).
- Không triển khai chủ đề Tết Nguyên Đán hay giao diện quản trị chọn mùa trong đợt này.
- Khả năng hỗ trợ lịch âm sẽ nằm hoàn toàn bên trong gói chủ đề tương lai (như `themes/tet/`) khi đến lúc triển khai.
