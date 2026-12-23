# Feature Specification: Đơn Xin Phép Tham Gia Buổi Sinh Hoạt / Meeting

**Feature Branch**: `077-join-meeting-permission-request`

**Created**: 2026-12-16

**Status**: Draft (Clarified)

**Input**: User description: "Tôi muốn làm thêm 1 đơn xin phép trong mục permission-request, đơn xin phép tham gia vào 1 buổi meeting, biết rằng người này chưa có trong buổi meeting đó"

## Clarifications

### Session 2026-12-16

- Q: Cơ chế phê duyệt đơn xin tham gia buổi sinh hoạt sẽ hoạt động như thế nào? → A: Tự động duyệt ngay (Auto-Approve) nếu thỏa đầy đủ điều kiện hợp lệ.
- Q: Hệ thống có kiểm tra và chặn theo giới hạn số ghế trống của buổi sinh hoạt không? → A: Có, kiểm tra và chặn nếu hết chỗ theo công thức ghế trống hiện tại (`MAX_SEATS - (số người tham gia đang hoạt động - số người có đơn xin vắng hợp lệ) > 0`).
- Q: Phạm vi giao diện người dùng (Client Scope) cho đợt này là gì? → A: Chỉ triển khai trên Backend và Web Frontend trước (Zalo Mini App nằm ngoài phạm vi đợt này).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Thành viên gửi đơn xin tham gia vào một buổi sinh hoạt chưa có tên mình và được tự động duyệt (Priority: P1)

Là một thành viên chưa có tên trong danh sách tham gia của một buổi sinh hoạt (meeting) sắp diễn ra, tôi muốn mở mục Đơn xin phép trên Web, chọn loại đơn "Xin tham gia buổi sinh hoạt", chọn buổi sinh hoạt mong muốn (còn ghế trống) và nhập lý do để gửi yêu cầu tham gia. Hệ thống xác minh rằng tôi hiện chưa phải là người tham gia của buổi đó, buổi sinh hoạt chưa bắt đầu và vẫn còn ghế trống; sau đó lập tức tự động phê duyệt đơn và bổ sung tôi vào danh sách tham gia của buổi sinh hoạt đích.

**Why this priority**: Đây là luồng nghiệp vụ cốt lõi (MVP), giải quyết trọn vẹn nhu cầu cho phép thành viên chủ động đăng ký tham gia vào một buổi sinh hoạt khi chưa có tên trong buổi đó mà không cần quản trị viên can thiệp thủ công.

**Independent Test**: Có thể kiểm thử độc lập bằng cách đăng nhập với tài khoản một thành viên không thuộc buổi sinh hoạt M (diễn ra trong tương lai, còn ít nhất 1 ghế trống), mở form tạo đơn xin phép trên Web, chọn loại đơn "Xin tham gia buổi sinh hoạt", chọn buổi M, nhập lý do và gửi; xác minh đơn được tạo với trạng thái đã phê duyệt ngay lập tức, thành viên xuất hiện trong danh sách tham gia của buổi M và số ghế trống của buổi M giảm đi 1.

**Acceptance Scenarios**:

1. **Given** Thành viên chưa có trong danh sách tham gia của buổi sinh hoạt M, buổi M chưa bắt đầu và số ghế trống của buổi M lớn hơn 0, **When** Thành viên chọn loại đơn "Xin tham gia buổi sinh hoạt", chọn buổi M, nhập lý do và gửi đơn, **Then** Hệ thống tự động phê duyệt đơn ngay lập tức, thêm thành viên vào danh sách tham gia của buổi M và hiển thị đơn ở trạng thái đã phê duyệt.
2. **Given** Thành viên đã có tên trong danh sách tham gia đang hoạt động của buổi sinh hoạt M, **When** Thành viên cố gắng gửi đơn xin tham gia buổi M, **Then** Hệ thống từ chối yêu cầu và hiển thị thông báo rõ ràng rằng thành viên đã có mặt trong buổi sinh hoạt này.
3. **Given** Buổi sinh hoạt M đã bắt đầu hoặc đã kết thúc, **When** Thành viên cố gắng gửi đơn xin tham gia buổi M, **Then** Hệ thống từ chối yêu cầu và thông báo không thể xin tham gia buổi sinh hoạt đã diễn ra.

---

### User Story 2 - Kiểm soát sức chứa chỗ ngồi và ngăn chặn vượt quá giới hạn phòng (Priority: P1)

Khi thành viên chọn buổi sinh hoạt đích trên Web và gửi đơn xin tham gia, hệ thống tính toán số ghế khả dụng theo công thức chuẩn của hệ thống (tổng số ghế tối đa trừ đi số người tham gia đang hoạt động đã loại trừ những người có đơn xin vắng hợp lệ). Nếu buổi sinh hoạt không còn ghế trống, hệ thống chặn yêu cầu ngay lập tức; nếu có nhiều thành viên cùng xin ghế cuối cùng tại một thời điểm, hệ thống đảm bảo chỉ số lượng hợp lệ được ghi danh và không bao giờ vượt quá sức chứa.

**Why this priority**: Đảm bảo công bằng và an toàn sức chứa phòng học, đồng bộ hoàn toàn với quy tắc tính ghế trống đang áp dụng cho đơn đổi buổi sinh hoạt.

**Independent Test**: Có thể kiểm thử độc lập bằng cách thiết lập buổi sinh hoạt M đã đầy chỗ (ghế trống = 0) rồi gửi đơn xin tham gia -> hệ thống từ chối với thông báo hết chỗ; sau đó thêm 1 đơn xin vắng hợp lệ cho một người đang ở buổi M (làm ghế trống tăng lên 1) -> gửi lại đơn xin tham gia thành công.

**Acceptance Scenarios**:

1. **Given** Buổi sinh hoạt M có số ghế trống bằng 0, **When** Thành viên chưa có tên trong buổi M gửi đơn xin tham gia buổi M, **Then** Hệ thống từ chối yêu cầu và hiển thị thông báo "Buổi sinh hoạt đã hết chỗ ngồi", không tạo đơn và không thêm thành viên vào buổi M.
2. **Given** Buổi sinh hoạt M đã đạt đủ số người đăng ký tối đa nhưng có 1 người tham gia đã có đơn xin vắng hợp lệ (tức còn 1 ghế trống), **When** Thành viên mới gửi đơn xin tham gia buổi M, **Then** Hệ thống tính đúng còn 1 ghế trống, tự động duyệt đơn và thêm thành viên vào buổi M.
3. **Given** Buổi sinh hoạt M chỉ còn đúng 1 ghế trống và có 2 thành viên cùng gửi đơn xin tham gia đồng thời, **When** Hệ thống xử lý cả hai yêu cầu, **Then** Chỉ đúng 1 thành viên được chấp thuận và ghi danh vào buổi M, thành viên còn lại nhận thông báo buổi sinh hoạt đã hết chỗ.

---

### User Story 3 - Quản lý, hiển thị trực quan trên Web và gửi thông báo đa kênh (Priority: P2)

Thành viên và Quản trị viên/Trainer có thể dễ dàng nhận diện và thao tác với loại đơn "Xin tham gia buổi sinh hoạt" trên giao diện Web: dropdown chọn buổi sinh hoạt chỉ hiển thị các buổi sắp diễn ra mà thành viên chưa tham gia kèm số ghế trống còn lại; danh sách đơn xin phép hỗ trợ lọc và hiển thị rõ loại đơn mới; đồng thời hệ thống gửi thông báo văn bản thuần tới thành viên (xác nhận đã được ghi danh vào buổi sinh hoạt) và người phụ trách / quản trị viên của buổi sinh hoạt về biến động danh sách tham gia.

**Why this priority**: Hoàn thiện trải nghiệm vận hành đồng bộ với các loại đơn hiện có trên Web và đảm bảo minh bạch thông tin giữa học viên và người phụ trách buổi sinh hoạt.

**Independent Test**: Có thể kiểm thử độc lập trên giao diện Web bằng cách mở form tạo đơn (xác minh hiển thị số ghế trống và chỉ gợi ý buổi phù hợp), lọc danh sách đơn theo loại "Xin tham gia buổi sinh hoạt", xem chi tiết đơn và xác minh thông báo văn bản thuần được gửi tới thành viên cùng người phụ trách buổi sinh hoạt.

**Acceptance Scenarios**:

1. **Given** Thành viên mở form tạo đơn xin phép trên Web và chọn loại "Xin tham gia buổi sinh hoạt", **When** Danh sách buổi sinh hoạt tải xong, **Then** Hệ thống hiển thị các buổi sinh hoạt sắp diễn ra mà thành viên chưa tham gia kèm số ghế trống còn lại theo thời gian thực.
2. **Given** Đã có nhiều loại đơn xin phép trong hệ thống, **When** Người dùng lọc danh sách đơn trên Web theo loại "Xin tham gia buổi sinh hoạt", **Then** Danh sách chỉ hiển thị các đơn thuộc loại này với đầy đủ thông tin buổi sinh hoạt đích, thời gian, lý do và trạng thái đã phê duyệt.
3. **Given** Một đơn xin tham gia buổi sinh hoạt được tự động duyệt thành công, **When** Giao dịch hoàn tất, **Then** Hệ thống gửi thông báo dạng văn bản thuần tới thành viên (xác nhận lịch buổi sinh hoạt mới) và tới người phụ trách / quản trị viên buổi sinh hoạt về việc bổ sung thêm người tham gia.

---

### Edge Cases

- **Thành viên đã bị gỡ khỏi danh sách tham gia buổi sinh hoạt trước đó**: Nếu thành viên từng có tên nhưng đã bị gỡ khỏi buổi M (không còn là người tham gia đang hoạt động), hệ thống xem như thành viên hiện chưa có trong buổi M và cho phép nộp đơn xin tham gia lại; khi tự động duyệt, hệ thống ghi danh/khôi phục lại trạng thái tham gia của thành viên trong buổi M mà không gây lỗi trùng bản ghi.
- **Thành viên gửi lại đơn khi vừa được duyệt thành công**: Ngay sau khi đơn đầu tiên được tự động duyệt, thành viên đã trở thành người tham gia đang hoạt động của buổi M, nên mọi nỗ lực gửi lại đơn xin tham gia cho cùng buổi M đều bị chặn ngay bởi quy tắc kiểm tra thành viên đã có mặt.
- **Tranh chấp ghế cuối cùng (Race Condition)**: Khi buổi sinh hoạt chỉ còn 1 ghế trống và nhiều thành viên gửi đơn đồng thời, cơ chế xử lý nguyên tử đảm bảo tổng số người chiếm chỗ không bao giờ vượt quá sức chứa tối đa.
- **Buổi sinh hoạt vừa bắt đầu đúng lúc thành viên đang mở form**: Nếu thời điểm gửi đơn đã chạm hoặc vượt qua giờ bắt đầu của buổi sinh hoạt, hệ thống vẫn chặn tại bước xác thực và hiển thị thông báo lỗi thân thiện.
- **Thành viên đang tham gia các buổi sinh hoạt khác**: Việc xin tham gia buổi sinh hoạt M KHÔNG gỡ bỏ thành viên khỏi bất kỳ buổi sinh hoạt nào khác mà thành viên đang tham gia (khác với đơn xin đổi buổi sinh hoạt).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST bổ sung loại đơn xin phép mới là **Xin tham gia buổi sinh hoạt** vào danh mục các loại đơn trong mục quản lý đơn xin phép.
- **FR-002**: Hệ thống MUST cho phép thành viên tạo đơn xin tham gia bằng cách chọn một buổi sinh hoạt đích (bắt buộc) và nhập lý do xin tham gia (bắt buộc).
- **FR-003**: Hệ thống MUST xác thực rằng người tạo đơn hiện KHÔNG nằm trong danh sách người tham gia đang hoạt động của buổi sinh hoạt đích; nếu đã có tên trong buổi sinh hoạt đó, hệ thống MUST từ chối với thông báo lỗi rõ ràng.
- **FR-004**: Hệ thống MUST xác thực rằng buổi sinh hoạt đích tồn tại và chưa bắt đầu tại thời điểm gửi đơn; nếu buổi sinh hoạt đã bắt đầu hoặc đã kết thúc, hệ thống MUST từ chối yêu cầu.
- **FR-005**: Hệ thống MUST tính toán số ghế khả dụng của buổi sinh hoạt đích theo công thức hiện hành: `Số ghế tối đa - (Số người tham gia đang hoạt động - Số người tham gia có đơn xin vắng hợp lệ)`, và MUST từ chối yêu cầu nếu số ghế khả dụng nhỏ hơn hoặc bằng 0.
- **FR-006**: Hệ thống MUST tự động phê duyệt ngay (Auto-Approve) đơn xin tham gia buổi sinh hoạt khi toàn bộ điều kiện hợp lệ (chưa có mặt trong buổi, buổi chưa bắt đầu, còn ghế trống) được thỏa mãn.
- **FR-007**: Khi đơn được tự động phê duyệt, hệ thống MUST thực hiện lưu đơn ở trạng thái đã phê duyệt và ghi danh thành viên vào danh sách người tham gia của buổi sinh hoạt đích trong cùng một giao dịch nguyên tử (có cơ chế chống tranh chấp khi nhiều người gửi đồng thời), đảm bảo thành viên có thể điểm danh và tham gia bình thường.
- **FR-008**: Hệ thống MUST giữ nguyên tư cách tham gia của thành viên ở mọi buổi sinh hoạt khác (không gỡ thành viên khỏi bất kỳ buổi nào đang tham gia).
- **FR-009**: Hệ thống MUST ghi nhận nhật ký/chi tiết đơn rõ ràng (thời điểm thực hiện, buổi sinh hoạt đích, lý do) để phục vụ tra cứu và đối soát điểm danh.
- **FR-010**: Hệ thống MUST gửi thông báo dạng văn bản thuần (không chứa ký tự định dạng thô) tới thành viên (xác nhận tham gia buổi sinh hoạt) và tới người phụ trách / quản trị viên của buổi sinh hoạt đích khi đơn được tự động duyệt thành công.
- **FR-011**: Trên Web Frontend, hệ thống MUST hỗ trợ đầy đủ luồng tạo đơn (hiển thị danh sách buổi sắp diễn ra chưa tham gia kèm số ghế trống còn lại), hiển thị loại đơn mới trong bảng danh sách, bộ lọc theo loại đơn và xem chi tiết đơn.

### Key Entities

- **Đơn xin phép tham gia buổi sinh hoạt (Permission Request - Join Meeting)**: Đại diện cho yêu cầu xin gia nhập một buổi sinh hoạt cụ thể của một thành viên chưa có tên trong buổi đó. Bao gồm các thông tin cốt lõi: người yêu cầu, loại đơn (Xin tham gia buổi sinh hoạt), buổi sinh hoạt đích, lý do, trạng thái xử lý (đã phê duyệt khi hợp lệ) và thời điểm tạo/xử lý.
- **Buổi sinh hoạt (Meeting)**: Đại diện cho một buổi học/họp có lịch trình cụ thể (tiêu đề, thời gian bắt đầu, thời gian kết thúc, danh sách người tham gia và sức chứa chỗ ngồi tối đa).
- **Người tham gia buổi sinh hoạt (Meeting Participant)**: Đại diện cho mối liên kết ghi danh giữa một thành viên và một buổi sinh hoạt, xác định thành viên đó có mặt trong danh sách chính thức của buổi hay chưa.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Thành viên chưa có tên trong buổi sinh hoạt có thể chọn loại đơn mới, chọn buổi sinh hoạt còn chỗ trên Web và hoàn tất ghi danh tự động trong dưới 15 giây mà không cần quản trị viên duyệt thủ công.
- **SC-002**: Độ chính xác kiểm tra sức chứa đạt 100%, tuyệt đối không xảy ra tình trạng số người chiếm chỗ vượt quá sức chứa tối đa của buổi sinh hoạt ngay cả khi nhiều thành viên gửi đơn đồng thời.
- **SC-003**: 100% các yêu cầu không hợp lệ (thành viên đã có mặt trong buổi, buổi đã bắt đầu/kết thúc, hoặc buổi đã hết ghế trống) bị từ chối ngay với thông báo rõ ràng.
- **SC-004**: 100% các đơn xin tham gia được tự động duyệt đều phản ánh ngay lập tức trong danh sách người tham gia của buổi sinh hoạt đích, gửi thông báo văn bản thuần tới các bên liên quan và hiển thị chính xác khi lọc trên trang quản lý đơn xin phép Web.

## Assumptions

- Cấu hình số ghế tối đa của phòng sinh hoạt sử dụng giá trị sức chứa chung hiện đang áp dụng cho đơn đổi buổi sinh hoạt.
- Quyền tạo đơn xin tham gia buổi sinh hoạt áp dụng cho tất cả các thành viên đang hoạt động trong hệ thống (tương tự các loại đơn xin phép khác).
- Các buổi sinh hoạt phải được khởi tạo sẵn trên hệ thống trước khi thành viên có thể nhìn thấy và chọn để xin tham gia.
- Hệ thống thông báo đa kênh hiện có sẽ được tái sử dụng cho loại đơn mới này.
- **Phạm vi ngoài đợt này (Out of Scope)**: Giao diện trên Zalo Mini App chưa nằm trong phạm vi triển khai đợt này; đợt này tập trung hoàn thiện Backend và Web Frontend.
