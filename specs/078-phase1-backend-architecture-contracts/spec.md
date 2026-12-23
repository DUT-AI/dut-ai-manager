# Feature Specification: Pha 1 — Chốt Thiết Kế Đích Toàn Cục, Hợp Đồng Ranh Giới Module & Lược Đồ Dữ Liệu Thế Hệ Mới

**Feature Branch**: `078-phase1-backend-architecture-contracts`

**Created**: 2026-12-16

**Status**: Draft (Clarified)

**Input**: User description: "bắt đầu đi sâu chi tiết cho PHA 1"

## Clarifications

### Session 2026-12-16

- Q: Chiến lược dữ liệu hiện có khi nâng cấp Lược đồ Dữ liệu Đích là gì? → A: Bảo toàn & chuyển đổi 100% dữ liệu lịch sử đang hiệu lực (Zero-Loss Backfill).
- Q: Cấu trúc Sổ cái Bất biến cho Điểm thưởng & Vi phạm tổ chức như thế nào? → A: Giữ 2 phân hệ độc lập (`violation` và `bonus_point`), mỗi bên vận hành Sổ cái bất biến riêng.
- Q: Chính sách Hợp đồng REST API đối với Web Frontend & Zalo Mini App là gì? → A: Cho phép chuẩn hóa/đổi mới cả REST API Contract (Breaking v2) để thiết kế sạch từ gốc và cập nhật lại Web Frontend ở Pha 7.
- Q: Xử lý các bản ghi `violations` và `bonus_points` lịch sử đang ở trạng thái xóa mềm (`is_deleted = true`) như thế nào khi chuyển sang Sổ cái bất biến? → A: Dọn sạch (xóa hẳn, không mang sang Sổ cái mới) đối với các dòng `is_deleted = true` để nhẹ dữ liệu; chỉ giữ lại các dòng đang hiệu lực (`is_deleted = false`). Riêng dòng vi phạm `is_deleted = true` nào đang được tham chiếu bởi chi tiết hóa đơn cũ (`invoice_items`) thì giữ lại bút toán gốc kèm sinh tự động 1 bút toán đối ứng miễn trừ (`WAIVER`) để không gãy liên kết hóa đơn mà tổng lỗi hiệu lực vẫn bằng `0`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Khóa cứng ranh giới và cổng hợp đồng giao tiếp một chiều cho toàn bộ 16 phân hệ nghiệp vụ (Priority: P1)

Là đội ngũ phát triển và kiến trúc sư hệ thống trong giai đoạn đóng băng tính năng để đại tu theo mô hình thác nước, tôi cần toàn bộ 16 phân hệ nghiệp vụ của hệ thống có một bộ hợp đồng giao tiếp chính thức (dữ liệu đọc bất biến, yêu cầu hành động liên phân hệ và sự kiện tích hợp) được sắp xếp theo đồ thị một chiều không có bất kỳ vòng lặp nào, kèm quy tắc kiểm tra ranh giới tự động, để khi bắt đầu viết lại từng phân hệ từ Pha 3 đến Pha 6 thì không một phân hệ nào phải thọc sâu vào dữ liệu nội bộ của phân hệ khác hay phải quay lại sửa chữ ký giao tiếp lần thứ hai.

**Why this priority**: Đây là điều kiện tiên quyết số một của quy trình thác nước "chạm một lần — không sửa lại".

**Independent Test**: Có thể kiểm thử độc lập bằng cách chạy công cụ kiểm định ranh giới kiến trúc trên toàn bộ cây thư mục hợp đồng mới: xác nhận đồ thị phụ thuộc giữa 16 phân hệ là một chiều tuyệt đối (0 vòng lặp phụ thuộc), và mọi giao tiếp liên phân hệ theo kịch bản nghiệp vụ hiện có đều đã có đầy đủ cổng hợp đồng tương ứng.

**Acceptance Scenarios**:

1. **Given** Danh sách đầy đủ 16 phân hệ nghiệp vụ hiện có của hệ thống, **When** Đối chiếu biểu đồ phụ thuộc đích của Pha 1, **Then** Tất cả 16 phân hệ được phân tầng một chiều rõ ràng từ tầng Định danh & Tổ chức -> tầng Tài nguyên gốc -> tầng Quy trình & Sổ cái -> tầng Tiện ích, Báo cáo & Trợ lý AI mà không tồn tại bất kỳ cặp phân hệ nào phụ thuộc hai chiều vào nhau.
2. **Given** Các kịch bản nghiệp vụ liên phân hệ (đơn xin tham gia/đổi/vắng/đi trễ buổi sinh hoạt, đơn gia hạn bài tập, nhắc lịch trực nhật khi có người mới vào buổi họp, quét vi phạm, đối soát hóa đơn phạt và tra cứu qua trợ lý AI), **When** Rà soát các cổng hợp đồng đã định nghĩa ở Pha 1, **Then** 100% kịch bản đều có cổng hành động hoặc sự kiện chính thức mà không cần truy cập trực tiếp vào kho lưu trữ nội bộ của phân hệ khác.

---

### User Story 2 - Chuẩn hóa lược đồ dữ liệu đích một lần duy nhất kèm chuyển đổi bảo toàn 100% dữ liệu hiệu lực (Priority: P1)

Là người vận hành và phát triển hệ thống, tôi cần toàn bộ cấu trúc lưu trữ dữ liệu đích (bao gồm: hàng đợi sự kiện giao dịch tin cậy, trạng thái phép vắng/trễ và giữ chỗ tự chủ kèm kiểm soát tranh chấp trên buổi sinh hoạt, vòng đời trạng thái phê duyệt trên đơn xin phép, và hai sổ cái bất biến độc lập cho hai phân hệ Vi phạm và Điểm thưởng) được nâng cấp hoàn chỉnh kèm quy trình chuyển đổi bảo toàn 100% dữ liệu hiệu lực ngay trong Pha 1, để từ Pha 2 trở đi mọi phân hệ đều làm việc trực tiếp trên cấu trúc dữ liệu cuối cùng mà không phát sinh thêm đợt thay đổi cấu trúc lưu trữ nào nữa.

**Why this priority**: Đảm bảo giữ nguyên vẹn số liệu vận hành thực tế của CLB trong khi dọn sạch dữ liệu rác đã xóa và mở đường cho các phân hệ ở Pha 3–6 viết thẳng lên mô hình cuối cùng đúng một lần.

**Independent Test**: Có thể kiểm thử độc lập bằng cách nạp bộ dữ liệu mẫu đại diện đầy đủ các trạng thái lịch sử (đơn đang hiệu lực, đơn đã xóa mềm, người tham gia có đơn vắng/trễ, vi phạm hiệu lực, vi phạm đã xóa mềm có và không có liên kết hóa đơn, điểm thưởng hiệu lực và điểm thưởng đã xóa mềm), chạy nâng cấp lên phiên bản đích rồi đối soát số ghế trống, tổng điểm thưởng và tổng lỗi vi phạm hiệu lực trước và sau nâng cấp khớp 100%, đồng thời kiểm chứng hạ cấp (rollback) an toàn.

**Acceptance Scenarios**:

1. **Given** Cơ sở dữ liệu chứa dữ liệu lịch sử hiện có, **When** Thực thi bộ nâng cấp cấu trúc dữ liệu của Pha 1, **Then** Toàn bộ dữ liệu được chuyển đổi chính xác sang cấu trúc đích: đơn chưa xóa chuyển thành `Đã phê duyệt`, đơn đã xóa mềm chuyển thành `Đã hủy`; người tham gia buổi sinh hoạt được đồng bộ sẵn cờ vắng có phép và mốc giờ được phép đến trễ từ các đơn hiệu lực; các bản ghi Vi phạm và Điểm thưởng đang hiệu lực trở thành bút toán gốc, các bản ghi đã xóa mềm được dọn sạch (ngoại trừ vi phạm đã xóa mềm nhưng đang gắn với chi tiết hóa đơn cũ thì giữ bút toán gốc kèm sinh tự động 1 bút toán miễn trừ đối ứng để tổng lỗi vẫn bằng 0 và không gãy hóa đơn).
2. **Given** Cơ sở dữ liệu đã nâng cấp lên cấu trúc đích của Pha 1, **When** Thực thi quy trình hạ cấp (rollback), **Then** Hệ thống khôi phục lại nguyên vẹn cấu trúc bảng trước Pha 1 mà không bị kẹt ràng buộc khóa ngoại.

---

### User Story 3 - Thống nhất từ điển lỗi nghiệp vụ và chuẩn hóa hợp đồng giao tiếp đối ngoại v2 sạch từ gốc (Priority: P2)

Là người phát triển các phân hệ nghiệp vụ, tôi cần một danh mục lỗi nghiệp vụ chuẩn hóa hoàn toàn độc lập với giao thức truyền tải cùng quy ước hợp đồng giao tiếp đối ngoại v2 rõ ràng (sử dụng các hành động nghiệp vụ tường minh như hủy đơn, miễn trừ vi phạm, thu hồi điểm thưởng thay vì tận dụng thao tác xóa bản ghi để chạy logic ngầm), để các phân hệ Backend ở Pha 2–6 được xây dựng thuần khiết trước khi đồng bộ lại giao diện Web ở Pha 7.

**Why this priority**: Giải phóng Backend khỏi các thỏa hiệp thiết kế cũ trên tầng giao tiếp đối ngoại, đảm bảo hệ thống mới nhất quán từ lõi nghiệp vụ ra tới cổng giao tiếp bên ngoài.

**Independent Test**: Có thể kiểm thử độc lập bằng cách kiểm tra bộ từ điển lỗi nghiệp vụ chuẩn hóa bao phủ toàn bộ tình huống lỗi của 16 phân hệ, ánh xạ nhất quán sang định dạng phản hồi v2 và tự động che dấu dữ liệu nhạy cảm trong nhật ký.

**Acceptance Scenarios**:

1. **Given** Danh mục các tình huống lỗi nghiệp vụ của cả 16 phân hệ, **When** Đối chiếu với bộ phân loại lỗi chuẩn của Pha 1, **Then** Mọi tình huống lỗi đều khớp rõ ràng vào một nhóm lỗi nghiệp vụ cụ thể mà không phụ thuộc vào thư viện giao thức web.
2. **Given** Các hành động thay đổi trạng thái nghiệp vụ trước đây từng ẩn dưới thao tác xóa (như hủy đơn xin phép, gỡ lỗi vi phạm, thu hồi điểm thưởng), **When** Đối chiếu với bản quy hoạch cổng giao tiếp đối ngoại v2 của Pha 1, **Then** Tất cả đều được định nghĩa thành các hành động nghiệp vụ tường minh có truyền lý do và lưu vết người thực hiện.

---

### Edge Cases

- **Liên kết lịch sử giữa Hóa đơn (`invoice_items`) và Vi phạm (`violations`) đã bị xóa mềm**: Nếu một bản ghi vi phạm cũ có `is_deleted = true` nhưng mã định danh của nó vẫn nằm trong chi tiết hóa đơn cũ, quy trình nâng cấp không xóa dòng này mà giữ làm bút toán gốc kèm sinh tự động 1 bút toán miễn trừ đối ứng để bảo toàn tham chiếu hóa đơn và giữ tổng lỗi bằng 0.
- **Buổi sinh hoạt có người tham gia nộp đơn xin đi trễ (`LATE`)**: Dữ liệu người tham gia buổi sinh hoạt lưu trực tiếp cả trạng thái vắng có phép lẫn mốc thời gian dự kiến đến đã được phép trễ (backfill đầy đủ từ các đơn đi trễ đang hiệu lực) để phân hệ Buổi sinh hoạt tự chủ 100% khi điểm danh trực tiếp và khi đối soát cuối ngày.
- **Độ dài mã định danh phiên bản nâng cấp dữ liệu**: Mọi mã phiên bản nâng cấp cấu trúc dữ liệu phải tuân thủ nghiêm ngặt giới hạn tối đa 32 ký tự.
- **Phân quyền truy cập dữ liệu theo ngữ cảnh người thực hiện**: Mọi hợp đồng truy vấn dữ liệu định nghĩa ở Pha 1 (đặc biệt phục vụ Trợ lý AI) phải bắt buộc gắn kèm đối tượng định danh và quyền hạn của người yêu cầu.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST xác lập biểu đồ phân tầng phụ thuộc một chiều (0 vòng lặp) cho toàn bộ 16 phân hệ:
  - Tầng 1 (Định danh & Tổ chức): Người dùng (`user`), Phân quyền (`rbac`), Xác thực (`auth`), Nhóm (`team`).
  - Tầng 2 (Tài nguyên gốc): Buổi sinh hoạt (`meeting`), Bài tập (`homework`), Trực nhật (`duty`).
  - Tầng 3 (Quy trình & Sổ cái): Đơn xin phép (`permission_request`), Vi phạm (`violation`), Điểm thưởng (`bonus_point`).
  - Tầng 4 (Tiện ích, Tổng hợp & Trợ lý AI): Nhắc lịch (`reminder`), Tích hợp Zalo (`zalo`), Thanh toán (`billing`), Chi phí (`expense`), Báo cáo (`report`), Trợ lý AI (`chatbot`).
- **FR-002**: Mỗi phân hệ có cung cấp dữ liệu hoặc hành động cho phân hệ khác MUST có một tệp hợp đồng công khai duy nhất định nghĩa rõ: các mô hình dữ liệu đọc bất biến, chữ ký các cổng hành động công khai (bắt buộc kèm ngữ cảnh người thực hiện khi cần kiểm soát quyền) và các sự kiện tích hợp.
- **FR-003**: Cổng hợp đồng và lược đồ dữ liệu đích của phân hệ Buổi sinh hoạt (`meeting`) MUST bổ sung kiểm soát phiên bản chống tranh chấp trên buổi sinh hoạt, đồng thời lưu trữ tự chủ trạng thái vắng có phép và mốc giờ xin đến trễ hợp lệ ngay trên bản ghi người tham gia để phân hệ Buổi sinh hoạt tự tính ghế trống, tự chấm điểm danh và tự đối soát cuối ngày mà không phụ thuộc ngược vào phân hệ Đơn xin phép.
- **FR-004**: Cổng hợp đồng của phân hệ Bài tập (`homework`) MUST cung cấp đầy đủ hành động điều chỉnh và khôi phục hạn nộp riêng của từng học viên để phân hệ Đơn xin phép gọi qua hợp đồng chính thức.
- **FR-005**: Lược đồ dữ liệu đích ở Pha 1 MUST bổ sung cấu trúc lưu trữ cho **Hàng đợi Sự kiện Giao dịch (Outbox)** bao gồm: định danh sự kiện, loại sự kiện, dữ liệu sự kiện, trạng thái xử lý (`Chờ gửi`, `Đang xử lý`, `Đã hoàn tất`, `Thất bại vĩnh viễn`), số lần thử lại, thời điểm cho phép thử lại tiếp theo và thông tin lỗi gần nhất.
- **FR-006**: Lược đồ dữ liệu đích của Đơn xin phép MUST chuyển sang mô hình vòng đời trạng thái tường minh (`Đã gửi`, `Đã phê duyệt`, `Từ chối`, `Đã hủy`) kèm thông tin người quyết định, thời điểm quyết định, người hủy, thời điểm hủy và lý do hủy; quy trình backfill MUST chuyển đơn cũ chưa xóa thành `Đã phê duyệt` và đơn cũ đã xóa mềm thành `Đã hủy` (lấy dấu thời gian cập nhật làm thời điểm hủy), sau đó loại bỏ sự phụ thuộc vào cờ xóa mềm cho quy trình đơn.
- **FR-007**: Hai phân hệ Vi phạm (`violation`) và Điểm thưởng (`bonus_point`) MUST giữ ranh giới độc lập và mỗi phân hệ vận hành một Sổ cái Bất biến riêng (hỗ trợ bút toán ghi nhận gốc mang dấu dương và bút toán đối ứng miễn trừ/thu hồi mang dấu âm có tham chiếu tới bút toán gốc và nguồn phát sinh), đồng thời giữ nguyên mã định danh của các bản ghi lịch sử được giữ lại để bảo toàn tham chiếu từ Hóa đơn (`billing`).
- **FR-008**: Quy trình backfill dữ liệu lịch sử cho hai Sổ cái Vi phạm và Điểm thưởng MUST dọn sạch (xóa bỏ) các bản ghi cũ có cờ xóa mềm để tinh gọn dữ liệu và loại bỏ cột xóa mềm; ngoại trừ các bản ghi vi phạm đã xóa mềm nhưng đang được chi tiết hóa đơn (`invoice_items`) tham chiếu thì MUST giữ lại làm bút toán gốc kèm sinh tự động 1 bút toán đối ứng miễn trừ (`WAIVER`) sao cho tổng lỗi hiệu lực bằng 0 và khóa tham chiếu hóa đơn không bị đứt.
- **FR-009**: Toàn bộ quy trình nâng cấp lược đồ dữ liệu ở Pha 1 MUST đảm bảo bảo toàn 100% số liệu hiệu lực trước và sau chuyển đổi (số ghế trống các buổi sắp tới, danh sách đơn hợp lệ, tổng lỗi vi phạm hiệu lực, tổng điểm thưởng hiệu lực), hỗ trợ hạ cấp cấu trúc an toàn và có mã phiên bản không vượt quá 32 ký tự.
- **FR-010**: Hệ thống MUST định nghĩa bộ phân loại lỗi nghiệp vụ chuẩn hóa độc lập giao vận và quy hoạch chuẩn hợp đồng giao tiếp đối ngoại v2 (thay thế các thao tác xóa mang ngữ nghĩa hủy đơn, miễn phạt, thu hồi điểm bằng các hành động nghiệp vụ tường minh, và che dấu thông tin nhạy cảm khi ghi nhật ký lỗi) để áp dụng xuyên suốt từ Pha 2 và đồng bộ lên giao diện Web ở Pha 7.
- **FR-011**: Hệ thống MUST thiết lập cấu hình quy tắc kiểm định ranh giới kiến trúc khớp 100% với biểu đồ phân tầng ở `FR-001`.

### Key Entities

- **Hợp đồng Công khai Phân hệ (Module Public Contract)**: Giao diện chính thức duy nhất mà một phân hệ mở ra cho các phân hệ tầng trên sử dụng.
- **Sự kiện Hàng đợi Giao dịch (Outbox Event)**: Bản ghi sự kiện nghiệp vụ được lưu nguyên tử cùng giao dịch dữ liệu chính để tiến trình nền phát tán đáng tin cậy.
- **Hồ sơ Ghi danh & Chuyên cần Tự chủ (Self-Contained Meeting Enrollment)**: Bản ghi thành viên của buổi sinh hoạt nắm giữ đầy đủ tư cách tham gia, trạng thái vắng có phép và mốc thời gian được phép đến trễ mà không cần tra cứu chéo sang đơn xin phép.
- **Đơn Xin Phép theo Máy Trạng Thái (Stateful Permission Request)**: Yêu cầu xin phép có vòng đời trạng thái rõ ràng từ lúc gửi, xét duyệt đến khi hủy bỏ có kiểm toán.
- **Bút toán Sổ cái Vi phạm & Sổ cái Điểm thưởng (Violation Ledger Entry & Bonus Point Ledger Entry)**: Hai sổ cái bất biến độc lập, trong đó mọi điều chỉnh giảm/gỡ từ sau thời điểm nâng cấp đều thực hiện qua bút toán đối ứng tham chiếu về bút toán gốc.
- **Lỗi Nghiệp vụ Chuẩn hóa (Canonical Domain Error)**: Thực thể biểu diễn sự cố nghiệp vụ thuần túy, tách rời hoàn toàn khỏi mã lỗi giao thức mạng.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% (16/16) phân hệ trong hệ thống được định nghĩa rõ vị trí phân tầng và cổng hợp đồng giao tiếp với **0 vòng lặp phụ thuộc** trong biểu đồ kiến trúc.
- **SC-002**: 100% các luồng giao tiếp liên phân hệ được bao phủ bởi hợp đồng đã chốt, đảm bảo từ Pha 3 đến Pha 6 **0 lần phải sửa lại cấu trúc bảng dữ liệu hay chữ ký hợp đồng liên phân hệ**.
- **SC-003**: Kiểm thử đối soát trước và sau nâng cấp dữ liệu đạt độ khớp **100%** trên cả 4 chỉ số hiệu lực (số ghế trống buổi sinh hoạt, số đơn hiệu lực, số vi phạm hiệu lực theo từng thành viên, tổng điểm thưởng hiệu lực theo từng thành viên), không còn bản ghi rác đã xóa mềm dư thừa và không đứt bất kỳ tham chiếu hóa đơn nào.
- **SC-004**: 100% các tình huống lỗi nghiệp vụ và các hành động hủy/miễn trừ/thu hồi điểm được quy hoạch hoàn chỉnh vào bộ lỗi chuẩn và hợp đồng đối ngoại v2.

## Assumptions

- Đợt đại tu diễn ra trong trạng thái đóng băng tính năng mới (Feature Freeze) cho tới khi hoàn tất Pha 7.
- Giao diện Web Frontend sẽ được cập nhật đồng bộ với Hợp đồng REST API v2 tại Pha 7 trước khi mở lại phát triển tính năng mới.
- Tất cả dấu thời gian trong hợp đồng dữ liệu và cấu trúc lưu trữ mới tuân thủ nghiêm ngặt chuẩn UTC có nhận biết múi giờ.
