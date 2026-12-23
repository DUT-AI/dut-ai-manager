# Feature Specification: Trang Trí Giao Diện Giáng Sinh Phong Cách Thị Trấn Bắc Cực (Web & PWA)

**Feature Branch**: `074-christmas-ui-theme`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "Trang trí không khí Giáng sinh nhẹ nhàng, tinh tế cho Web/PWA DUT AI Manager theo phong cách Thị trấn Bắc Cực ở 4 Góc (Storybook Corners): đổi biểu tượng nhận diện mang phong cách Noel, hiệu ứng tuyết rơi tinh tế, thanh tiêu đề đêm đông có đèn và xe trượt tuyết tuần lộc, thẻ tiểu cảnh nhà gỗ ở đáy thanh điều hướng, tuần lộc ló đầu trên thẻ tổng quan, người tuyết vẫy tay góc trợ lý AI và vòng nguyệt quế trang đăng nhập."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Nhận Diện Thương Hiệu Giáng Sinh Đồng Bộ Trên Web Và Ứng Dụng Cài Đặt PWA (Priority: P1)

Thành viên và khách truy cập DUT AI Manager nhìn thấy phiên bản Giáng sinh của linh vật robot DUT AI — giữ nguyên dáng tròn và sắc xanh navy đặc trưng nhưng đội thêm mũ ông già Noel đỏ và quàng khăn đỏ nhỏ — xuất hiện đồng bộ ở biểu tượng tab trình duyệt, biểu tượng ứng dụng khi cài đặt lên màn hình chính điện thoại hoặc máy tính, thanh tiêu đề trên giao diện quản trị và logo tròn tại màn hình đăng nhập.

**Why this priority**: Đổi nhận diện biểu tượng là yếu tố tạo không khí Giáng sinh rõ ràng, tức thì và ít rủi ro nhất, mang lại dấu ấn mùa lễ ngay cả khi người dùng chỉ mở ứng dụng từ màn hình chính hoặc liếc nhìn thanh tab trình duyệt.

**Independent Test**: Có thể kiểm thử độc lập bằng cách bật chủ đề Giáng sinh, sau đó kiểm tra biểu tượng tab trình duyệt, biểu tượng ứng dụng khi cài đặt PWA, thanh tiêu đề bên trong hệ thống và trang đăng nhập để xác nhận tất cả đều hiển thị cùng một phiên bản robot Noel rõ nét, cân đối.

**Acceptance Scenarios**:

1. **Given** chủ đề Giáng sinh đang được kích hoạt, **When** người dùng mở trang web trên trình duyệt hoặc mở ứng dụng đã cài trên màn hình chính, **Then** biểu tượng tab trình duyệt, biểu tượng ứng dụng PWA, logo thanh tiêu đề và logo tròn trang đăng nhập đều hiển thị phiên bản robot DUT AI đội mũ ông già Noel và quàng khăn đỏ đồng bộ.
2. **Given** biểu tượng được hiển thị ở kích thước rất nhỏ trên thanh tab trình duyệt hoặc cỡ trung bình trên thanh tiêu đề, **When** người dùng quan sát, **Then** hình dáng chú robot gốc và chiếc mũ Noel vẫn rõ ràng, sắc nét và không bị méo hay cắt mất chi tiết.
3. **Given** chủ đề Giáng sinh bị tắt hoặc đã qua thời hạn mùa lễ, **When** người dùng truy cập lại ứng dụng web, **Then** logo trên thanh tiêu đề, logo trang đăng nhập và biểu tượng tab trình duyệt quay về phiên bản robot DUT AI nguyên bản.

---

### User Story 2 - Thanh Tiêu Đề Đêm Đông Và Quyền Chủ Động Điều Khiển Hiệu Ứng Tuyết Rơi (Priority: P1)

Khi sử dụng DUT AI Manager trong mùa lễ, thành viên thấy thanh tiêu đề nền tối mang không khí đêm đông với dây đèn lễ hội phát sáng thở dịu dọc mép dưới và hình bóng xe trượt tuyết cùng hai chú tuần lộc lướt êm ngang bầu trời theo chu kỳ giãn cách. Thành viên có thể bấm nút bông tuyết ngay trên thanh tiêu đề để chuyển nhanh qua 3 chế độ hiệu ứng rơi (**Toàn trang nhẹ**, **Chỉ trong thanh tiêu đề**, hoặc **Tắt hiệu ứng**), và lựa chọn cá nhân được ghi nhớ cho những lần mở lại sau.

**Why this priority**: Đảm bảo không khí Giáng sinh tinh tế mà vẫn tôn trọng tối đa sự tập trung khi thành viên làm việc hằng ngày (xem báo cáo, duyệt đơn, nộp bài tập) và đảm bảo hiệu ứng không bao giờ cản trở thao tác.

**Independent Test**: Có thể kiểm thử độc lập bằng cách mở bất kỳ trang nào trong khu vực quản trị, kiểm tra dây đèn và xe trượt tuyết trên thanh tiêu đề, bấm nút bông tuyết để luân phiên đủ 3 chế độ tuyết rơi, tải lại trang để xác minh lựa chọn được ghi nhớ, đồng thời bấm các nút và nhập liệu dưới lớp tuyết rơi để xác nhận thao tác bình thường.

**Acceptance Scenarios**:

1. **Given** chủ đề Giáng sinh đang bật và người dùng chưa từng tùy chỉnh chế độ tuyết (thiết bị không yêu cầu giảm chuyển động), **When** người dùng mở giao diện web, **Then** thanh tiêu đề hiển thị dây đèn phát sáng thở dịu, xe trượt tuyết kéo bởi hai tuần lộc lướt êm theo chu kỳ giãn cách, và chế độ tuyết mặc định là **Toàn trang nhẹ** (hạt tuyết ánh xanh băng dịu nổi rõ trên cả nền tối lẫn nền sáng, xen kẽ rất thưa các hộp quà nhỏ rơi chậm).
2. **Given** người dùng đang ở chế độ **Toàn trang nhẹ**, **When** người dùng bấm nút bông tuyết trên thanh tiêu đề lần thứ nhất, **Then** hiệu ứng chuyển sang **Chỉ trong thanh tiêu đề** (vùng nội dung làm việc hoàn toàn tĩnh, tuyết chỉ rơi gọn trong nền tối thanh tiêu đề); bấm lần thứ hai chuyển sang **Tắt hiệu ứng**; bấm lần thứ ba quay lại **Toàn trang nhẹ**.
3. **Given** người dùng đã chọn chế độ **Chỉ trong thanh tiêu đề** hoặc **Tắt hiệu ứng**, **When** người dùng tải lại trang hoặc mở lại vào hôm sau trên cùng trình duyệt, **Then** hệ thống giữ nguyên chế độ người dùng đã chọn thay vì tự bật lại mặc định.
4. **Given** chế độ tuyết đang bật ở bất kỳ trang nào, **When** người dùng bấm nút, chọn bộ lọc, cuộn bảng dữ liệu hoặc nhập văn bản vào biểu mẫu, **Then** mọi thao tác đều diễn ra bình thường và không bị lớp hiệu ứng chặn hay gây bấm nhầm.
5. **Given** thiết bị của người dùng đang bật thiết lập ưu tiên giảm chuyển động, **When** người dùng truy cập ứng dụng lần đầu, **Then** hệ thống tự động đặt mặc định ở chế độ **Tắt hiệu ứng** và tạm ngưng chuyển động bay ngang/nhấp nháy liên tục; người dùng vẫn có thể chủ động bật lại nếu muốn.

---

### User Story 3 - Thẻ Tiểu Cảnh Nhà Gỗ Mùa Đông Và Đếm Ngược Giáng Sinh Tại Đáy Thanh Điều Hướng (Priority: P2)

Thẻ trạng thái hoạt động (`ONLINE`) ở đáy thanh điều hướng được nâng cấp thành một thẻ tiểu cảnh mùa đông ấm áp gồm bầu trời đêm có sao lấp lánh, trăng khuyết, ngôi nhà gỗ nhỏ với cửa sổ tỏa ánh sáng vàng ấm và làn khói mảnh từ ống khói, hai cây thông trang trí, đồi tuyết phủ và chú robot DUT AI đội mũ Noel. Bên dưới tiểu cảnh vẫn giữ nguyên chỉ báo `ONLINE` quen thuộc cùng dòng đếm ngược Giáng sinh tự động cập nhật theo ngày Việt Nam (`UTC+7`).

**Why this priority**: Đây là điểm nhấn cảm xúc đặc trưng của phong cách "Thị trấn Bắc Cực" giúp thành viên nhìn thấy ngay không khí ấm cúng ở góc thanh điều hướng mỗi ngày mà không làm ảnh hưởng đến bố cục vùng nội dung chính.

**Independent Test**: Có thể kiểm thử độc lập bằng cách kiểm tra thẻ đáy thanh điều hướng trên cả màn hình máy tính và ngăn kéo menu di động, đồng thời mô phỏng các mốc ngày `23/12`, `24/12`, `25/12` và `28/12` (giờ Việt Nam) để xác minh câu thông điệp đếm ngược hiển thị chính xác và không bao giờ hiện số âm.

**Acceptance Scenarios**:

1. **Given** chủ đề Giáng sinh đang bật và hôm nay là ngày 23/12 theo giờ Việt Nam, **When** thành viên xem đáy thanh điều hướng trên máy tính hoặc mở ngăn kéo menu trên điện thoại, **Then** thẻ tiểu cảnh nhà gỗ đêm đông hiển thị đầy đủ các chi tiết minh họa, giữ nguyên nhãn trạng thái `ONLINE` kèm đèn báo xanh, và hiển thị dòng đếm ngược chính xác `"Còn 2 ngày tới Noel"`.
2. **Given** ngày hiện tại theo giờ Việt Nam là 24/12, **When** thành viên xem thẻ tiểu cảnh, **Then** dòng đếm ngược hiển thị `"Đêm Giáng sinh an lành"`.
3. **Given** ngày hiện tại theo giờ Việt Nam là 25/12, **When** thành viên xem thẻ tiểu cảnh, **Then** dòng đếm ngược hiển thị `"Chúc mừng Giáng sinh!"`.
4. **Given** ngày hiện tại theo giờ Việt Nam nằm từ 26/12 đến hết ngày 02/01, **When** thành viên xem thẻ tiểu cảnh, **Then** dòng trạng thái mùa lễ hiển thị lời chúc cuối năm/chào năm mới (không bao giờ hiển thị số ngày âm như `"Còn -1 ngày"`).

---

### User Story 4 - Các Nhân Vật Giáng Sinh Tương Tác Nhẹ Ở Góc Trang Tổng Quan Và Trang Đăng Nhập (Priority: P2)

Tại các góc trống phù hợp trên Trang Tổng quan và Trang Đăng nhập, hệ thống bố trí các nhân vật Giáng sinh hài hòa theo tinh thần kể chuyện 4 góc:
- Trên **Trang Tổng quan**: một huy hiệu mùa lễ nhỏ gọn cạnh lời chào người dùng; chú tuần lộc mũi đỏ (Rudolph) ló đầu bám nhẹ ở mép trên bên phải thẻ "Tổng quan tháng" với mũi đỏ phát sáng dịu khi di chuột vào; nút trợ lý AI nổi ở góc dưới phải đội thêm mũ ông già Noel nhỏ, đứng cạnh chú người tuyết vẫy tay có thể bấm vào để nhận lời chúc Giáng sinh/lời nhắc vui mang chất CLB DUT AI.
- Trên **Trang Đăng nhập**: góc trên bên trái thẻ đăng nhập gắn vòng nguyệt quế lá thông với nơ đỏ; bên trong thẻ hiển thị biểu tượng robot Noel cùng lời chúc ngắn gọn; trên màn hình đủ rộng, góc dưới bên phải hiển thị dải đồi tuyết kèm người tuyết, cây thông và hộp quà hài hòa cạnh thương hiệu DUT AI.

**Why this priority**: Mang lại trải nghiệm sinh động, có điểm nhấn đáng nhớ cho các thành viên CLB và biến những góc màn hình vốn trống thành khoảnh khắc vui vẻ nho nhỏ mà không xâm lấn vùng dữ liệu.

**Independent Test**: Có thể kiểm thử độc lập bằng cách mở Trang Tổng quan để kiểm tra huy hiệu chào, tuần lộc ló đầu (di chuột xác nhận mũi phát sáng), mũ Noel trên nút trợ lý AI và bấm vào chú người tuyết để xem bong bóng lời chúc luân phiên/ẩn; sau đó đăng xuất mở Trang Đăng nhập trên cả màn hình máy tính và điện thoại để xác nhận vòng nguyệt quế, lời chúc và tiểu cảnh góc dưới bên phải hiển thị gọn gàng, không che trường nhập liệu.

**Acceptance Scenarios**:

1. **Given** thành viên đang xem Trang Tổng quan trên máy tính, **When** thành viên nhìn thẻ "Tổng quan tháng", **Then** chú tuần lộc Rudolph ló đầu gọn gàng ngay trên mép trên bên phải của thẻ, không che khuất bất kỳ tiêu đề hay con số nào, và mũi đỏ phát sáng dịu khi thành viên di chuột vào.
2. **Given** thành viên thấy chú người tuyết vẫy tay đứng cạnh nút trợ lý AI ở góc dưới bên phải, **When** thành viên bấm vào chú người tuyết lần đầu, **Then** chú nhún nhẹ và hiển thị bong bóng thoại chứa một lời chúc/lời nhắc Giáng sinh ngắn mang phong cách CLB DUT AI; bấm các lần tiếp theo sẽ chuyển sang lời chúc khác rồi ẩn bong bóng thoại ở cuối chu kỳ.
3. **Given** thành viên bấm vào bong bóng thoại hoặc mở khung trò chuyện của nút trợ lý AI, **When** khung trò chuyện mở ra, **Then** khung trò chuyện hiển thị rõ ràng, không bị chú người tuyết hay chiếc mũ Noel che khuất nút đóng hay ô nhập tin nhắn.
4. **Given** người dùng chưa đăng nhập mở Trang Đăng nhập trên màn hình máy tính, **When** trang hiển thị xong, **Then** vòng nguyệt quế nằm gọn ở góc trên bên trái thẻ đăng nhập, bên trong thẻ có biểu tượng robot Noel và lời chúc ngắn, góc dưới bên phải hiển thị dải đồi tuyết cùng người tuyết, cây thông và hộp quà mà không cản trở việc đọc hay thao tác với biểu mẫu đăng nhập.
5. **Given** người dùng mở Trang Đăng nhập hoặc Trang Tổng quan trên màn hình điện thoại nhỏ, **When** trang hiển thị, **Then** các tiểu cảnh góc tự thu gọn hoặc ẩn hợp lý để không gây tràn ngang màn hình và không che lấp các nút hành động chính.

---

### User Story 5 - Vòng Đời Kích Hoạt Tự Động Theo Mùa Lễ Và Hoàn Nguyên Nguyên Bản (Priority: P3)

Hệ thống tự động kích hoạt toàn bộ giao diện Giáng sinh trong khung thời gian mùa lễ định trước (mặc định từ ngày `01/12` đến hết ngày `02/01` theo giờ Việt Nam `UTC+7`) và tự động trở về giao diện nguyên bản sau khi kết thúc kỳ lễ. Đội ngũ vận hành có thể chủ động ghi đè toàn hệ thống (buộc bật sớm để xem trước hoặc buộc tắt ngay nếu cần) mà không phải gỡ bỏ từng phần trang trí. Đồng thời, các màn hình chuyên dụng toàn màn hình (như giao diện điểm danh Robot check-in) luôn được giữ nguyên sạch sẽ, không phủ trang trí lễ hội.

**Why this priority**: Đảm bảo tính bền vững qua nhiều mùa lễ, giúp việc ra mắt và hoàn nguyên giao diện nhẹ nhàng, an toàn, không ảnh hưởng tới các màn hình vận hành chuyên biệt.

**Independent Test**: Có thể kiểm thử độc lập bằng cách kiểm tra ứng dụng với 3 trạng thái cấu hình vận hành (Tự động theo lịch trong/ngoài khung ngày 01/12–02/01, Bắt buộc bật, Bắt buộc tắt) và truy cập màn hình điểm danh Robot check-in khi chủ đề đang bật để xác minh màn hình đó hoàn toàn miễn trừ hiệu ứng.

**Acceptance Scenarios**:

1. **Given** cấu hình hệ thống đặt ở chế độ **Tự động theo lịch** và ngày hiện tại nằm trong khoảng `01/12` đến hết `02/01` (giờ Việt Nam), **When** người dùng mở ứng dụng, **Then** toàn bộ lớp trang trí Giáng sinh được kích hoạt tự động.
2. **Given** cấu hình hệ thống đặt ở chế độ **Tự động theo lịch** và ngày hiện tại nằm sau `02/01` đến trước `01/12` (giờ Việt Nam), **When** người dùng mở ứng dụng, **Then** ứng dụng tự động quay về giao diện nguyên bản mà không hiển thị dây đèn, xe trượt tuyết, tiểu cảnh nhà gỗ, tuần lộc, người tuyết, vòng nguyệt quế hay tuyết rơi.
3. **Given** đội ngũ vận hành chuyển cấu hình sang **Bắt buộc tắt** ngay giữa mùa lễ (hoặc **Bắt buộc bật** trước mùa lễ để kiểm duyệt), **When** người dùng tải lại ứng dụng, **Then** giao diện phản ánh đúng trạng thái ghi đè toàn hệ thống.
4. **Given** chủ đề Giáng sinh đang bật trên toàn hệ thống, **When** người dùng truy cập màn hình chuyên dụng điểm danh Robot check-in toàn màn hình, **Then** màn hình này không hiển thị tuyết rơi, đèn lễ hội hay các nhân vật trang trí để đảm bảo thao tác điểm danh rõ ràng, tập trung.

---

### Edge Cases

- **Thiết bị bật chế độ giảm chuyển động**: Mọi chuyển động liên tục (tuyết rơi, xe trượt tuyết lướt ngang, đèn thở sáng, khói bay, vẫy tay) phải tự động tạm dừng hoặc giữ ở trạng thái tĩnh nhẹ nhàng khi người dùng bật ưu tiên giảm chuyển động trên thiết bị.
- **Màn hình nhỏ và ngăn kéo điều hướng di động**: Trên màn hình điện thoại hẹp, các chi tiết mở rộng như dải đồi tuyết bên phải trang đăng nhập và xe trượt tuyết trên thanh tiêu đề phải tự thu gọn hoặc ẩn hợp lý để tránh che khuất văn bản, nút bấm và tránh phát sinh thanh cuộn ngang; chú người tuyết cạnh nút trợ lý AI phải thu gọn kích thước an toàn và thẻ tiểu cảnh nhà gỗ hiển thị gọn trong ngăn kéo menu.
- **Chuyển tab trình duyệt hoặc thu nhỏ cửa sổ**: Khi người dùng chuyển sang tab khác hoặc thu nhỏ trình duyệt, các chuyển động trang trí nên tự tạm nghỉ để tiết kiệm pin và tài nguyên thiết bị, rồi tiếp tục mượt mà khi người dùng quay lại.
- **Mốc chuyển giao ngày lễ theo múi giờ Việt Nam**: Khi người dùng ở gần nửa đêm các ngày `23/12 → 24/12`, `24/12 → 25/12`, `25/12 → 26/12` hoặc `02/01 → 03/01`, bộ đếm ngược và trạng thái kích hoạt mùa lễ phải tính nhất quán theo múi giờ Việt Nam (`UTC+7`), không bao giờ lệch ngày hay xuất hiện số âm.
- **Bấm nhanh liên tiếp vào các nút tương tác**: Bấm liên tiếp vào chú người tuyết hoặc nút bông tuyết trên thanh tiêu đề không được làm xuất hiện nhiều bong bóng thoại chồng nhau hay làm lệch trạng thái hiển thị so với lựa chọn đã lưu.
- **Trình duyệt chặn hoặc không hỗ trợ lưu tùy chọn cục bộ**: Nếu thiết bị đang ở chế độ riêng tư hạn chế lưu trữ cục bộ, nút đổi chế độ tuyết vẫn hoạt động bình thường trong phiên hiện tại mà không gây lỗi hay gián đoạn ứng dụng.
- **Biến thiên độ dài nội dung trên giao diện quản trị**: Khi trang có nhiều nội dung cần cuộn dài, hiệu ứng tuyết rơi vẫn phủ đều khung nhìn hiện tại, không bị đứt đoạn hoặc trôi theo nội dung cuộn.
- **Khung trò chuyện trợ lý AI mở rộng**: Khi người dùng mở khung trò chuyện nổi từ nút trợ lý AI, bong bóng thoại của chú người tuyết tự động ẩn đi để tránh chồng chéo thông tin.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI hiển thị phiên bản Giáng sinh của linh vật robot DUT AI (giữ nguyên dáng và màu xanh navy đặc trưng, thêm mũ ông già Noel đỏ và khăn quàng đỏ) đồng bộ tại biểu tượng tab trình duyệt, biểu tượng ứng dụng cài đặt PWA, thanh tiêu đề giao diện quản trị và logo tròn trang đăng nhập khi chủ đề Giáng sinh đang bật.
- **FR-002**: Hệ thống PHẢI bổ sung trang trí đêm đông cho thanh tiêu đề gồm dây đèn lễ hội phát sáng thở dịu dọc mép dưới và hình bóng xe trượt tuyết cùng hai tuần lộc lướt êm ngang thanh tiêu đề theo chu kỳ giãn cách.
- **FR-003**: Hệ thống PHẢI cung cấp nút bông tuyết ngay trên thanh tiêu đề cho phép thành viên chuyển luân phiên giữa 3 chế độ hiệu ứng rơi: **Toàn trang nhẹ** (mặc định), **Chỉ trong thanh tiêu đề**, và **Tắt hiệu ứng**, đồng thời ghi nhớ lựa chọn cá nhân trên thiết bị cho các lần truy cập tiếp theo.
- **FR-004**: Lớp hiệu ứng tuyết rơi (ánh xanh băng pastel dịu nổi bật trên cả nền sáng và nền tối, pha rất thưa hộp quà nhỏ) PHẢI hoàn toàn không cản trở thao tác chuột, chạm, cuộn trang hay nhập liệu của người dùng.
- **FR-005**: Hệ thống PHẢI tôn trọng thiết lập ưu tiên giảm chuyển động của thiết bị bằng cách mặc định tắt hiệu ứng rơi và ngưng các chuyển động lặp liên tục đối với thiết bị đó, đồng thời vẫn cho phép thành viên chủ động bật lại nếu muốn.
- **FR-006**: Hệ thống PHẢI nâng cấp thẻ trạng thái hoạt động ở đáy thanh điều hướng (trên cả thanh điều hướng máy tính và ngăn kéo menu di động) thành thẻ tiểu cảnh nhà gỗ đêm đông (bầu trời sao, trăng khuyết, nhà gỗ sáng đèn có khói nhẹ, hai cây thông, đồi tuyết, robot DUT AI Noel), vẫn giữ nguyên chỉ báo trạng thái `ONLINE` đang hoạt động và hiển thị dòng đếm ngược Giáng sinh tự động theo múi giờ Việt Nam (`UTC+7`).
- **FR-007**: Dòng đếm ngược trên thẻ tiểu cảnh PHẢI tuân thủ chính xác các mốc ngày theo giờ Việt Nam:
  - Trước ngày `24/12`: `"Còn X ngày tới Noel"` (với `X` là số ngày tính tới `25/12`).
  - Ngày `24/12`: `"Đêm Giáng sinh an lành"`.
  - Ngày `25/12`: `"Chúc mừng Giáng sinh!"`.
  - Từ `26/12` đến hết `02/01`: `"Chúc mừng năm mới!"` hoặc lời chúc mùa lễ cuối năm tương đương (tuyệt đối không hiển thị số âm).
- **FR-008**: Trên Trang Tổng quan, hệ thống PHẢI hiển thị: (a) huy hiệu mùa lễ nhỏ gọn cạnh lời chào, (b) chú tuần lộc Rudolph ló đầu bám nhẹ ở mép trên bên phải thẻ "Tổng quan tháng" với hiệu ứng mũi đỏ sáng dịu khi di chuột vào mà không che khuất chữ hoặc số, và (c) chiếc mũ ông già Noel nhỏ gắn ở góc nút trợ lý AI nổi.
- **FR-009**: Hệ thống PHẢI hiển thị chú người tuyết vẫy tay nhỏ đứng cạnh nút trợ lý AI nổi. Khi người dùng bấm vào chú người tuyết, chú thực hiện phản hồi nhún nhẹ và hiển thị bong bóng thoại chứa lời chúc hoặc lời nhắc Giáng sinh ngắn gọn mang bản sắc CLB DUT AI theo chu kỳ luân phiên (bấm qua hết lời chúc sẽ ẩn bong bóng; khi mở khung trò chuyện trợ lý AI thì bong bóng tự ẩn).
- **FR-010**: Trên Trang Đăng nhập, hệ thống PHẢI hiển thị vòng nguyệt quế lá thông với nơ đỏ ở góc trên bên trái thẻ đăng nhập, huy hiệu lời chúc ngắn bên trong thẻ, và (trên màn hình đủ rộng) dải đồi tuyết kèm người tuyết, cây thông và hộp quà ở góc dưới bên phải hài hòa với hình ảnh thương hiệu DUT AI.
- **FR-011**: Hệ thống PHẢI hỗ trợ vòng đời kích hoạt chủ đề theo mùa lễ với 3 chế độ vận hành toàn hệ thống: **Tự động theo lịch** (mặc định từ `01/12` đến hết `02/01` theo giờ Việt Nam), **Bắt buộc bật**, và **Bắt buộc tắt** để hoàn nguyên nhanh về giao diện nguyên bản khi kết thúc kỳ lễ hoặc khi cần kiểm duyệt.
- **FR-012**: Hệ thống PHẢI loại trừ toàn bộ lớp trang trí và hiệu ứng Giáng sinh trên các màn hình chuyên dụng toàn màn hình (như màn hình điểm danh Robot check-in), đồng thời tự thu gọn hoặc ẩn các chi tiết góc hợp lý trên màn hình điện thoại để không che nội dung và không tạo thanh cuộn ngang.

### Key Entities

- **Cấu hình Chủ đề Mùa lễ**: Đại diện cho trạng thái kích hoạt toàn hệ thống (`Tự động theo lịch`, `Bắt buộc bật`, `Bắt buộc tắt`) và khung thời gian áp dụng (`01/12` đến hết `02/01` theo giờ Việt Nam).
- **Tùy chọn Hiệu ứng Cá nhân**: Lưu trữ chế độ hiệu ứng tuyết rơi mà từng thành viên lựa chọn trên thiết bị hiện tại (`Toàn trang nhẹ`, `Chỉ trong thanh tiêu đề`, `Tắt hiệu ứng`).
- **Thông điệp Chúc Mừng Mùa Lễ**: Tập hợp ngắn gọn các lời chúc Giáng sinh và lời nhắc thân thiện mang bản sắc CLB DUT AI dùng để hiển thị luân phiên trong bong bóng thoại khi tương tác với chú người tuyết.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% các thao tác quản trị cốt lõi (đăng nhập, xem báo cáo, duyệt đơn phép, nộp bài tập, mở và trò chuyện với trợ lý AI) vẫn thực hiện trọn vẹn mà không xảy ra tình trạng lớp hiệu ứng chặn thao tác hoặc gây bấm nhầm trên cả máy tính và điện thoại.
- **SC-002**: Thành viên có thể chuyển đổi hoặc tắt hoàn toàn hiệu ứng tuyết rơi trong đúng **1 thao tác bấm** (tối đa 3 lần bấm để đi qua cả 3 chế độ) trực tiếp từ thanh tiêu đề, và lựa chọn được duy trì 100% sau khi tải lại trang.
- **SC-003**: 0 lỗi tràn màn hình ngang và 0 chi tiết trang trí che khuất văn bản, số liệu thống kê hay nút hành động chính trên các kích thước màn hình phổ biến (điện thoại 375px, máy tính bảng 768px và máy tính 1280px+).
- **SC-004**: 100% các mốc ngày lễ từ `01/12` đến hết `02/01` và ngoài khung ngày này (theo giờ Việt Nam `UTC+7`) hiển thị đúng trạng thái kích hoạt và đúng thông điệp đếm ngược, không bao giờ xuất hiện số ngày âm.
- **SC-005**: Đội ngũ vận hành có thể buộc bật hoặc hoàn nguyên toàn bộ ứng dụng web về giao diện nguyên bản chỉ qua **1 thiết lập cấu hình duy nhất** (không cần chỉnh sửa thủ công nhiều màn hình).
- **SC-006**: Khi mở ứng dụng trên thiết bị bật chế độ giảm chuyển động, 100% chuyển động lặp liên tục (tuyết rơi, xe trượt tuyết, đèn nhấp nháy, khói, vẫy tay) đều tự động dừng hoặc tĩnh ngay từ lần truy cập đầu tiên.

## Assumptions

- **Phạm vi nền tảng**: Đợt trang trí này chỉ áp dụng cho ứng dụng **Web và PWA** của DUT AI Manager; ứng dụng Zalo Mini App không nằm trong phạm vi lần này.
- **Khung ngày mùa lễ mặc định**: Tự động kích hoạt từ `01/12` đến hết `02/01` theo múi giờ Việt Nam (`Asia/Ho_Chi_Minh`, `UTC+7`).
- **Biểu tượng ứng dụng PWA tĩnh**: Các biểu tượng tĩnh khi cài đặt PWA ra màn hình chính điện thoại/máy tính được cập nhật trong đợt phát hành mùa lễ và hoàn nguyên về biểu tượng gốc ở đợt phát hành sau lễ (các hệ điều hành di động không tự đổi biểu tượng ứng dụng đã cài theo ngày giờ).
- **Không ảnh hưởng nghiệp vụ**: Toàn bộ thay đổi chỉ tác động lớp hiển thị và trải nghiệm người dùng phía giao diện, không thay đổi dữ liệu máy chủ, quy trình phân quyền hay cơ chế xác thực hiện hành.
- **Bản mẫu tham chiếu**: Định hướng thẩm mỹ, vị trí các nhân vật và tiểu cảnh được thống nhất từ bản mẫu tương tác *Thị trấn Bắc Cực ở 4 Góc* (`noel-creative-story-corners.html`) đã được phê duyệt trong phiên brainstorming.
- **Dữ liệu lời chúc**: Nội dung các lời chúc Giáng sinh/lời nhắc trên chú người tuyết do nhóm sản phẩm định nghĩa sẵn (3–5 câu ngắn gọn, thân thiện, mang bản sắc CLB DUT AI) và không yêu cầu trang quản trị riêng để chỉnh sửa lời chúc trong đợt này.
