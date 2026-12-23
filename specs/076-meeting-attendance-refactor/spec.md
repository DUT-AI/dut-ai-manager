# Feature Specification: Tái cấu trúc Quản lý Trạng thái Tham dự, Đơn phép Buổi họp và Check-in

**Feature Branch**: `076-meeting-attendance-refactor`

**Created**: 2026-12-10

**Status**: Draft

**Input**: User description: "Tái cấu trúc toàn diện phần quản lý trạng thái của từng người tham gia buổi họp (Meeting Participant), các loại đơn xin phép liên quan đến buổi họp (`ABSENCE`, `LATE`, `CHANGE_MEETING`) và luồng điểm danh (check-in / check-out). Tách bạch trạng thái hiện diện thực tế (`NOT_CHECKED_IN`, `CHECKED_IN`, `CHECKED_OUT`, `ABSENT`) với đánh giá chuyên cần (`ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED`, `ABSENT_EXCUSED`, `ABSENT_UNEXCUSED`); bổ sung phương thức điểm danh (`ADMIN`, `CARD`, `FACE`); thống nhất thời gian ân hạn đi trễ 5 phút toàn hệ thống; chặn nộp đơn phép liên quan buổi họp sau thời điểm bắt đầu (`start_time`); ưu tiên trạng thái do Admin/Trainer chỉnh tay hơn tác vụ đối soát tự động 23:59; triển khai trọn gói Backend trước, sau đó đến Frontend."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tách bạch trạng thái hiện diện thực tế, đánh giá chuyên cần và phương thức điểm danh (Priority: P1)

Quản trị viên, giảng viên (Trainer) và học viên (Trainee) khi xem chi tiết một buổi họp sẽ thấy rõ ba thông tin độc lập nhưng nhất quán cho mỗi người tham gia: (1) họ hiện đang ở giai đoạn hiện diện nào (`NOT_CHECKED_IN`, `CHECKED_IN`, `CHECKED_OUT`, hoặc `ABSENT`), (2) kết quả đánh giá chuyên cần tương ứng (`ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED`, `ABSENT_EXCUSED`, `ABSENT_UNEXCUSED`, hoặc chưa chốt khi buổi họp chưa kết thúc và chưa điểm danh), và (3) họ đã điểm danh bằng phương thức nào (`ADMIN`, `CARD`, hay `FACE`). Việc học viên nộp đơn xin đi trễ không làm họ bị hiển thị nhầm là đã có mặt, và việc check-out khi ra về không xóa mất lịch sử đi trễ của họ.

**Why this priority**: Đây là mô hình nghiệp vụ nền tảng (Single Source of Truth) giải quyết triệt để mọi sai lệch hiện có về hiển thị sĩ số, đếm người trong phòng, tính điểm đánh giá buổi học và tổng kết vi phạm.

**Independent Test**: Có thể kiểm thử độc lập bằng cách tạo một buổi họp với các thành viên ở đủ kịch bản (chưa đến có đơn trễ, check-in đúng giờ trong 5 phút ân hạn, check-in trễ có đơn trong hạn, check-in trễ vượt hạn đơn, check-out sau khi đi trễ, vắng có phép, vắng không phép) và kiểm tra 3 trường dữ liệu (`attendance_status`, đánh giá chuyên cần, `check_in_method`) cùng thống kê sĩ số phản ánh chính xác 100% thực tế.

**Acceptance Scenarios**:

1. **Given** học viên A nằm trong danh sách buổi họp lúc 14:00 và đã nộp đơn xin đi trễ trước 14:00 (dự kiến đến 14:20), **When** chưa có thao tác check-in thực tế nào, **Then** trạng thái hiện diện của A vẫn là `NOT_CHECKED_IN`, `check_in_method` trống, A không bị tính là đã tham gia trong tỷ lệ check-in, nhưng hệ thống vẫn hiển thị rõ dấu hiệu A đang có đơn xin đi trễ.
2. **Given** học viên B check-in bằng thẻ lúc 14:04 cho buổi họp bắt đầu lúc 14:00 (trong ngưỡng ân hạn 5 phút), **When** hệ thống ghi nhận điểm danh, **Then** trạng thái hiện diện là `CHECKED_IN`, đánh giá chuyên cần là `ON_TIME`, và phương thức điểm danh là `CARD`.
3. **Given** học viên C check-in bằng nhận diện khuôn mặt lúc 14:15 cho buổi họp bắt đầu lúc 14:00 (không có đơn xin trễ), **When** C thực hiện check-out lúc 16:00, **Then** trạng thái hiện diện chuyển từ `CHECKED_IN` sang `CHECKED_OUT`, đánh giá chuyên cần vẫn giữ nguyên là `LATE_UNEXCUSED`, và phương thức điểm danh vẫn giữ là `FACE`.
4. **Given** học viên A ở kịch bản 1 thực sự check-in lúc 14:18 (không vượt quá giờ dự kiến 14:20 trong đơn xin trễ), **When** hệ thống ghi nhận điểm danh, **Then** trạng thái hiện diện là `CHECKED_IN` và đánh giá chuyên cần là `LATE_EXCUSED`; nếu A đến lúc 14:25 (vượt quá giờ dự kiến 14:20), đánh giá chuyên cần là `LATE_UNEXCUSED`.
5. **Given** học viên A có đơn xin đi trễ nhưng kết thúc buổi họp vẫn không hề check-in, **When** hệ thống tổng kết chuyên cần, **Then** trạng thái hiện diện là `ABSENT` và đánh giá chuyên cần là `ABSENT_UNEXCUSED` (đơn xin đi trễ không miễn trách nhiệm khi vắng toàn buổi).
6. **Given** phòng sinh hoạt đang có 10 người `CHECKED_IN` đúng giờ và 3 người `CHECKED_IN` đi trễ, **When** hệ thống tính toán công suất phòng hiện tại (`CapacityMonitor`), **Then** tổng số người đang có mặt trong phòng được tính chính xác là 13 người.

---

### User Story 2 - Chuẩn hóa quy tắc nộp, xóa và khôi phục đơn phép buổi họp (Priority: P1)

Học viên và thành viên khi nộp đơn xin vắng (`ABSENCE`), đơn xin đi trễ (`LATE`) hoặc đơn đổi buổi sinh hoạt (`CHANGE_MEETING`) được hệ thống thẩm định chặt chẽ ngay từ đầu: chỉ người thuộc danh sách buổi họp mới được nộp đơn cho buổi đó, mọi đơn đều phải nộp **trước giờ bắt đầu (`start_time`)** của buổi họp liên quan, không được nộp trùng hoặc xung đột loại đơn trên cùng một buổi họp, và khi hủy hoặc khôi phục đơn từ thùng rác thì trạng thái tham dự được đồng bộ lại nhất quán mà không làm hỏng dữ liệu check-in thực tế.

**Why this priority**: Đóng toàn bộ các lỗ hổng nghiệp vụ nghiêm trọng (như đổi buổi sau khi đã vắng để né vi phạm, nộp đơn vắng hồi tố, xung đột đơn `ABSENCE`/`LATE`, hoặc xóa/khôi phục đơn gây mất đồng bộ dữ liệu).

**Independent Test**: Có thể kiểm thử độc lập bằng cách thử nộp, xóa và khôi phục từng loại đơn `ABSENCE`, `LATE`, `CHANGE_MEETING` ở cả các tình huống hợp lệ lẫn vi phạm điều kiện biên (sau `start_time`, không phải thành viên buổi họp, đã check-in, đã có đơn khác cùng buổi, buổi đích hết chỗ) và xác nhận phản hồi cùng trạng thái participant tương ứng.

**Acceptance Scenarios**:

1. **Given** buổi họp M1 bắt đầu lúc 14:00 và thời điểm hiện tại là 14:01, **When** học viên cố gắng nộp đơn `ABSENCE`, `LATE` hoặc `CHANGE_MEETING` (chọn M1 làm buổi cũ hoặc buổi đích), **Then** hệ thống từ chối với thông báo rõ ràng rằng đã quá hạn nộp đơn (phải nộp trước giờ bắt đầu buổi họp).
2. **Given** người dùng U không có tên trong danh sách tham gia buổi họp M1, **When** U cố gắng nộp đơn `ABSENCE` hoặc `LATE` cho M1, **Then** hệ thống từ chối và thông báo người dùng không thuộc danh sách tham gia buổi họp này.
3. **Given** học viên A đã có một đơn `ABSENCE` còn hiệu lực cho buổi họp M1, **When** A cố gắng nộp thêm đơn `LATE` hoặc thêm một đơn `ABSENCE` khác cho M1, **Then** hệ thống từ chối và yêu cầu hủy đơn hiện tại trước khi tạo đơn mới.
4. **Given** học viên A có đơn `ABSENCE` cho M1 (trước giờ họp, trạng thái hiện diện `NOT_CHECKED_IN`), **When** A thực tế vẫn đến check-in đúng giờ vào M1, **Then** hệ thống ghi nhận `CHECKED_IN` và `ON_TIME` theo thực tế hiện diện mà không bị trạng thái vắng có phép cũ che khuất.
5. **Given** học viên A có đơn `LATE` cho M1 và đã check-in trễ lúc 14:15 (`CHECKED_IN` + `LATE_EXCUSED`), **When** đơn `LATE` đó bị xóa, **Then** dữ liệu điểm danh thực tế (`CHECKED_IN`, thời gian check-in, phương thức check-in) được giữ nguyên và đánh giá chuyên cần tự động được tính lại thành `LATE_UNEXCUSED`.
6. **Given** giảng viên (Trainer) hoặc học viên (Trainee) nộp đơn `CHANGE_MEETING` hợp lệ từ M1 (chưa bắt đầu, chưa check-in) sang M2 (chưa bắt đầu, còn ghế trống), **When** đơn được tạo thành công, **Then** người đó được rút khỏi M1, hủy các đơn `ABSENCE`/`LATE` đang hiệu lực ở M1, và được thêm vào M2 với đúng vai trò (`TRAINER`/`TRAINEE`) ban đầu.
7. **Given** một đơn phép buổi họp nằm trong thùng rác được yêu cầu khôi phục, **When** điều kiện hợp lệ vẫn còn thỏa mãn (ví dụ vẫn trước `start_time`, không xung đột đơn khác, còn chỗ đối với đổi ca), **Then** hệ thống khôi phục đơn và đồng bộ lại trạng thái liên quan; nếu không còn thỏa mãn điều kiện hợp lệ, hệ thống từ chối khôi phục kèm lý do cụ thể.

---

### User Story 3 - Thống nhất luồng Check-in / Check-out đa phương thức và độ tin cậy đồng bộ (Priority: P2)

Tất cả các kênh điểm danh — điểm danh bằng nhận diện khuôn mặt/ảnh (`FACE`), điểm danh bằng mã thẻ (`CARD`), và điểm danh thủ công bởi quản trị viên/giảng viên (`ADMIN`) — cùng sử dụng một bộ quy tắc đánh giá duy nhất (ngưỡng trễ 5 phút, kiểm tra đơn xin trễ, cửa sổ thời gian hợp lệ, chống trùng lặp). Đồng thời, thao tác check-out ghi nhận giờ ra về và chuyển trạng thái hiện diện sang `CHECKED_OUT` mà không làm sai lệch đánh giá chuyên cần hay ghi đè mã chống trùng của check-in.

**Why this priority**: Loại bỏ hoàn toàn tình trạng cùng một hành động check-in nhưng kết quả, ngưỡng trễ, xử lý trùng lặp và kiểm soát quyền lại khác nhau giữa các kênh.

**Independent Test**: Có thể kiểm thử độc lập bằng cách thực hiện check-in lặp lại qua từng kênh (`FACE`, `CARD`, `ADMIN`), kiểm tra check-in sau giờ kết thúc buổi họp bị từ chối, gửi retry cùng mã idempotency cho cả check-in và check-out, và kiểm tra đồng bộ ngoại tuyến với mốc thời gian quá khứ.

**Acceptance Scenarios**:

1. **Given** buổi họp diễn ra từ 14:00 đến 16:00, **When** một người dùng thực hiện check-in bằng thẻ hoặc khuôn mặt vào lúc 13:45 (trong vòng 30 phút trước giờ bắt đầu) hoặc 14:10 (trong giờ họp), **Then** hệ thống chấp nhận và ghi nhận đúng trạng thái hiện diện, chuyên cần và phương thức (`CARD` hoặc `FACE`).
2. **Given** buổi họp diễn ra từ 14:00 đến 16:00 và hiện tại là 16:05 (buổi họp đã kết thúc), **When** người dùng cố gắng check-in bằng thẻ hoặc khuôn mặt, **Then** hệ thống từ chối vì buổi họp đã kết thúc (không còn cho phép check-in trễ 30 phút sau giờ kết thúc).
3. **Given** học viên đã check-in thành công (kể cả khi có đánh giá là `LATE_EXCUSED`), **When** học viên quẹt thẻ lại hoặc thiết bị gửi lại yêu cầu check-in trùng lặp, **Then** hệ thống báo đã điểm danh trước đó, không ghi đè mốc `check_in_at` ban đầu, không ghi đè phương thức điểm danh ban đầu, và không gửi trùng thông báo.
4. **Given** thiết bị điểm danh gửi sự kiện check-in với mã chống trùng `E1` rồi sau đó gửi sự kiện check-out với mã `E2`, **When** mạng chập chờn khiến thiết bị gửi lại sự kiện check-in `E1` hoặc sự kiện check-out `E2` (kèm mốc thời gian ngoại tuyến `client_time`), **Then** cả hai đều được nhận diện là yêu cầu trùng lặp và bỏ qua an toàn, không làm sai lệch trạng thái; đồng thời check-out ngoại tuyến tìm đúng buổi họp theo mốc thời gian check-out thực tế.
5. **Given** một yêu cầu gọi chức năng check-in hoặc check-out không có quyền điểm danh hợp lệ, **When** gửi yêu cầu đến hệ thống, **Then** hệ thống từ chối truy cập thay vì cho phép điểm danh công khai không xác thực.

---

### User Story 4 - Quyền ưu tiên chỉnh tay của Admin/Trainer và đối soát tự động 23:59 (Priority: P2)

Quản trị viên và giảng viên phụ trách buổi họp có thể điểm danh nhanh từng người, điểm danh hàng loạt, hoặc mở hộp thoại chỉnh sửa chi tiết trạng thái hiện diện, đánh giá chuyên cần và giờ check-in/check-out của bất kỳ thành viên nào (ví dụ: đặc cách chuyển sang "Vắng có phép" hoặc "Trễ có phép" ngay cả khi học viên không kịp nộp đơn). Khi Admin/Trainer đã chỉnh tay trạng thái, hệ thống đánh dấu quyết định này là ưu tiên cao nhất để tác vụ tự động đối soát lúc 23:59 (sau độ trễ quy định) tôn trọng hoàn toàn, không ghi đè lại và không tạo vi phạm trái với quyết định của Admin/Trainer.

**Why this priority**: Trong vận hành thực tế, Admin/Trainer thường xử lý các trường hợp ngoại lệ trực tiếp trên hệ thống; việc tác vụ tự động ghi đè ngược và phạt oan học viên sau 2 ngày gây mất lòng tin và tốn công xóa vi phạm thủ công.

**Independent Test**: Có thể kiểm thử độc lập bằng cách để Admin chỉnh tay một học viên chưa check-in thành `ABSENT` + `ABSENT_EXCUSED` (không có đơn phép) hoặc điểm danh nhanh (`ADMIN`), sau đó chạy tác vụ đối soát cuối ngày và xác nhận trạng thái được giữ nguyên, không phát sinh vi phạm ngoài ý muốn.

**Acceptance Scenarios**:

1. **Given** học viên A không check-in và không có đơn xin vắng, Admin/Trainer chỉnh tay trạng thái của A thành `ABSENT` và `ABSENT_EXCUSED`, **When** tác vụ đối soát điểm danh tự động 23:59 chạy cho ngày diễn ra buổi họp đó, **Then** tác vụ giữ nguyên trạng thái `ABSENT_EXCUSED` do Admin đã chốt và **không** tạo vi phạm vắng không phép cho A.
2. **Given** học viên B check-in trễ lúc 14:20 không có đơn phép (`LATE_UNEXCUSED`), Admin/Trainer chỉnh tay đánh giá chuyên cần của B thành `LATE_EXCUSED` (hoặc `ON_TIME`), **When** tác vụ đối soát tự động 23:59 chạy, **Then** tác vụ giữ nguyên quyết định của Admin và không tạo vi phạm đi trễ cho B.
3. **Given** giảng viên bấm "Điểm danh nhanh" hoặc "Điểm danh hàng loạt" cho các học viên chưa điểm danh, **When** thao tác hoàn tất, **Then** các học viên được ghi nhận `attendance_status = CHECKED_IN`, `check_in_method = ADMIN`, và đánh giá chuyên cần được chốt nhất quán (không xảy ra trường hợp giao diện báo đúng giờ nhưng 2 ngày sau tác vụ tự động lại phạt đi trễ).
4. **Given** buổi họp diễn ra từ 06:00 đến 07:30 giờ Việt Nam và có học viên ở múi giờ `UTC+9` vi phạm (vắng không phép hoặc đến trễ quá giờ xin phép, không có chỉnh tay từ Admin), **When** tác vụ đối soát 23:59 chạy cho ngày lịch tổ chức tương ứng, **Then** tác vụ quét đúng buổi họp theo ngày lịch tổ chức (`Asia/Ho_Chi_Minh`, không bị lệch sang ngày hôm trước theo giờ UTC), tạo đúng 1 bản ghi vi phạm (không tạo trùng nếu tác vụ chạy lại), và mọi mốc giờ hiển thị trong lý do vi phạm cũng như thông báo cá nhân đều được quy đổi theo múi giờ cá nhân của thành viên đó kèm nhãn múi giờ (ví dụ `16:30 UTC+9` hoặc `14:30 UTC+7`).

---

### User Story 5 - Cập nhật đồng bộ giao diện người dùng cho Quản lý Buổi họp và Đơn phép (Priority: P3)

Sau khi hoàn thiện toàn bộ nghiệp vụ và dữ liệu phía máy chủ, giao diện người dùng được cập nhật đồng bộ để hiển thị trực quan và thao tác thuận tiện trên mô hình mới: bảng danh sách tham dự hiển thị rõ ràng trạng thái hiện diện, kết quả chuyên cần, và biểu tượng phương thức check-in (`Admin` / `Thẻ` / `Khuôn mặt`); hộp thoại chỉnh sửa trạng thái của Admin/Trainer cho phép chỉnh tách bạch trạng thái hiện diện và đánh giá chuyên cần kèm chỉ báo ghi đè thủ công; biểu mẫu nộp đơn phép hiển thị cảnh báo và chặn sớm các buổi họp đã bắt đầu hoặc đã có đơn xung đột.

**Why this priority**: Đảm bảo trải nghiệm quản trị và học viên đồng bộ 100% với mô hình dữ liệu mới sau khi nền tảng máy chủ đã ổn định (triển khai tuần tự Backend trước → Frontend sau theo yêu cầu).

**Independent Test**: Có thể kiểm thử độc lập trên giao diện web sau khi hoàn thành giai đoạn Backend bằng cách xem trang chi tiết buổi họp, thực hiện điểm danh nhanh/hàng loạt, chỉnh sửa trạng thái thủ công, và tạo/xóa đơn phép ở modal đơn từ để kiểm tra mọi nhãn, bộ lọc, thống kê và ràng buộc hoạt động trơn tru.

**Acceptance Scenarios**:

1. **Given** người dùng mở trang chi tiết một buổi họp, **When** danh sách Trainer và Trainee hiển thị, **Then** mỗi dòng thể hiện rõ trạng thái hiện diện, đánh giá chuyên cần (hoặc trạng thái đơn phép dự kiến nếu chưa check-in), và phương thức check-in (`Admin` / `Thẻ` / `Khuôn mặt`) nếu đã điểm danh.
2. **Given** Admin/Trainer mở modal chỉnh sửa trạng thái cho một thành viên, **When** chọn trạng thái hiện diện và đánh giá chuyên cần tương ứng (kèm giờ check-in/check-out nếu có) và lưu lại, **Then** hệ thống chỉ cho phép các tổ hợp trạng thái hợp lệ (ví dụ không thể chọn `CHECKED_IN` đi kèm `ABSENT_EXCUSED`), hiển thị rõ dấu hiệu "Đã chỉnh tay" sau khi lưu, và cập nhật ngay thẻ thống kê tỷ lệ tham gia.
3. **Given** giảng viên bấm "Điểm danh tất cả" cho các thành viên chưa điểm danh, **When** có thành viên đang có đơn xin đi trễ nhưng chưa check-in thực tế (`NOT_CHECKED_IN`), **Then** thao tác hàng loạt gửi một yêu cầu thống nhất xử lý đúng tất cả thành viên chưa check-in theo quy tắc nghiệp vụ thay vì bỏ sót hoặc gửi rời rạc nhiều yêu cầu.
4. **Given** học viên mở biểu mẫu tạo đơn phép buổi họp (`ABSENCE`, `LATE`, `CHANGE_MEETING`), **When** chọn buổi họp, **Then** danh sách chỉ hiển thị các buổi họp phù hợp (người dùng có tham gia và chưa tới giờ `start_time`), đồng thời hiển thị thông báo lỗi rõ ràng nếu có xung đột đơn.

---

### Edge Cases

- **Chuyển đổi dữ liệu lịch sử**: Toàn bộ dữ liệu thành viên tham dự buổi họp hiện có từ mô hình 1 trạng thái cũ (7 giá trị) phải được chuyển đổi chính xác sang 2 trường mới (`attendance_status` và đánh giá chuyên cần) cùng `check_in_method` phù hợp mà không mất mốc `check_in_at`, `check_out_at` hay ảnh điểm danh:
  - Dữ liệu cũ `NOT_JOINED` → `attendance_status = NOT_CHECKED_IN`, `punctuality_status = PENDING`.
  - Dữ liệu cũ `JOINED` → `attendance_status = CHECKED_IN`, `punctuality_status = ON_TIME`.
  - Dữ liệu cũ `COMPLETED` → `attendance_status = CHECKED_OUT`, `punctuality_status` tính lại theo mốc `check_in_at` và ngưỡng 5 phút (hoặc `ON_TIME` nếu không đủ thông tin).
  - Dữ liệu cũ `LATE_EXCUSED` có `check_in_at` → `attendance_status = CHECKED_OUT` (nếu có `check_out_at`) hoặc `CHECKED_IN`, `punctuality_status = LATE_EXCUSED`; nếu `LATE_EXCUSED` nhưng `check_in_at` rỗng → `attendance_status = NOT_CHECKED_IN` + `punctuality_status = PENDING` (nếu buổi chưa kết thúc) hoặc `ABSENT` + `ABSENT_UNEXCUSED` (nếu buổi đã kết thúc).
  - Dữ liệu cũ `LATE_UNEXCUSED` → `attendance_status = CHECKED_OUT` (nếu có `check_out_at`) hoặc `CHECKED_IN`, đánh giá chuyên cần `LATE_UNEXCUSED`.
  - Dữ liệu cũ `ABSENT_EXCUSED` / `ABSENT_UNEXCUSED` → `attendance_status = ABSENT` (hoặc `NOT_CHECKED_IN` nếu buổi chưa bắt đầu và có đơn vắng), đánh giá chuyên cần `ABSENT_EXCUSED` / `ABSENT_UNEXCUSED`.
  - Phương thức check-in lịch sử cho các bản ghi đã có `check_in_at`: nếu có ảnh điểm danh thì suy diễn `FACE`, ngược lại gán giá trị lịch sử phù hợp (không làm lỗi dữ liệu cũ).
- **Buổi họp không yêu cầu điểm danh (`require_check_in = false`)**: Tác vụ tự động 23:59 bỏ qua hoàn toàn việc xét vi phạm vắng/trễ; nếu người dùng vẫn check-in tự nguyện thì không bị đánh dấu đi trễ (`ON_TIME`).
- **Người dùng có 2 buổi họp trùng/sát khung giờ**: Khi check-in bằng thẻ hoặc khuôn mặt, hệ thống áp dụng cùng một nguyên tắc chọn buổi họp ưu tiên (ưu tiên buổi đang diễn ra, sau đó đến buổi sắp bắt đầu gần nhất trong cửa sổ 30 phút trước giờ bắt đầu và chưa kết thúc) nhất quán giữa các kênh.
- **Đánh giá 2 chiều sau buổi học & Trực nhật phòng Lab**: Nhắc nhở đánh giá buổi học và phạt quên đánh giá chỉ áp dụng cho người có trạng thái hiện diện thực tế là `CHECKED_IN` hoặc `CHECKED_OUT` (tuyệt đối không tính người mới chỉ có đơn `LATE` nhưng chưa đến). Lịch trực nhật loại trừ người vắng (`ABSENT` hoặc có đơn `ABSENCE` còn hiệu lực trước buổi họp).
- **Chỉnh sửa thời gian buổi họp (`start_time` / `end_time`) sau khi đã tạo**: Khi Admin dời lịch buổi họp chưa diễn ra, quy tắc đánh giá đi trễ (ngưỡng 5 phút) và hạn nộp đơn luôn dựa trên `start_time` hiện hành của buổi họp.
- **Tác vụ đối soát 23:59 chạy lại nhiều lần cho cùng một ngày**: Phải đảm bảo tính lũy đẳng — không tạo bản ghi vi phạm trùng lặp và không ghi đè các bản ghi đã được Admin chỉnh tay.
- **Học viên hủy điểm danh thủ công bởi Admin**: Khi Admin đặt lại một thành viên về `NOT_CHECKED_IN`, hệ thống xóa thời gian check-in/check-out, ảnh điểm danh và phương thức điểm danh; đồng thời tính lại đánh giá chuyên cần dựa trên đơn phép đang có hiệu lực (`ABSENT_EXCUSED` nếu có đơn vắng) hoặc đặt về `PENDING`.
- **Xóa đơn `CHANGE_MEETING`**: Vì đơn đổi ca đã chuyển người dùng sang buổi họp mới, hệ thống phải định rõ quy tắc nhất quán khi xóa đơn này — chỉ cho phép hoàn tác (chuyển ngược lại buổi cũ) nếu cả buổi cũ lẫn buổi mới đều chưa bắt đầu và người dùng chưa check-in ở buổi mới; nếu đã quá thời điểm đó thì từ chối xóa đơn đổi ca để bảo vệ tính toàn vẹn lịch sử.

## Requirements *(mandatory)*

### Functional Requirements

#### A. Mô hình Trạng thái Tham dự & Phương thức Check-in (Single Source of Truth)
- **FR-001**: Hệ thống MUST tách bạch trạng thái của mỗi thành viên tham dự buổi họp thành hai thuộc tính độc lập:
  - **Trạng thái hiện diện (`attendance_status`)**: gồm đúng 4 giá trị `NOT_CHECKED_IN` (Chưa đến), `CHECKED_IN` (Đang tham gia), `CHECKED_OUT` (Đã rời / Hoàn thành), và `ABSENT` (Vắng mặt).
  - **Đánh giá chuyên cần (`punctuality_status`)**: gồm đúng 6 giá trị không rỗng: `PENDING` (Chưa đánh giá — mặc định khi buổi họp chưa kết thúc và thành viên chưa check-in, chưa có đơn vắng hay chỉnh tay), `ON_TIME` (Đúng giờ), `LATE_EXCUSED` (Trễ có phép), `LATE_UNEXCUSED` (Trễ không phép), `ABSENT_EXCUSED` (Vắng có phép), và `ABSENT_UNEXCUSED` (Vắng không phép).
- **FR-002**: Hệ thống MUST lưu trữ và hiển thị thuộc tính **phương thức điểm danh (`check_in_method`)** với 3 giá trị chuẩn hóa: `ADMIN` (Admin/Trainer điểm danh thủ công), `CARD` (Điểm danh bằng mã thẻ), và `FACE` (Điểm danh bằng nhận diện khuôn mặt / ảnh); giá trị này rỗng khi chưa check-in.
- **FR-003**: Hệ thống MUST chỉ cho phép các tổ hợp hợp lệ giữa trạng thái hiện diện (`attendance_status`) và đánh giá chuyên cần (`punctuality_status`):
  - `NOT_CHECKED_IN`: chỉ được kết hợp với `PENDING`, hoặc `ABSENT_EXCUSED` (khi đã có đơn xin vắng hợp lệ hoặc được Admin/Trainer đánh dấu vắng có phép trước khi kết thúc buổi họp); nghiêm cấm gắn `ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED`, hoặc `ABSENT_UNEXCUSED`.
  - `CHECKED_IN` và `CHECKED_OUT`: chỉ được kết hợp với `ON_TIME`, `LATE_EXCUSED`, hoặc `LATE_UNEXCUSED`.
  - `ABSENT`: chỉ được kết hợp với `ABSENT_EXCUSED` hoặc `ABSENT_UNEXCUSED`.
- **FR-004**: Hệ thống MUST tập trung toàn bộ quy tắc tính toán và chuyển đổi trạng thái tham dự vào một bộ quy tắc nghiệp vụ trung tâm duy nhất (Single Source of Truth), ngăn chặn mọi luồng nghiệp vụ khác tự ý sửa đổi trực tiếp trạng thái tham dự trái quy tắc.
- **FR-005**: Hệ thống MUST đảm bảo mỗi người dùng chỉ có tối đa một bản ghi tham dự trong cùng một buổi họp (ràng buộc duy nhất theo cặp buổi họp và người dùng).

#### B. Quy tắc Điểm danh (Check-in / Check-out) & Công suất Phòng
- **FR-006**: Hệ thống MUST áp dụng thống nhất **thời gian ân hạn đi trễ là 5 phút** trên toàn bộ hệ thống (lúc check-in thời gian thực, lúc đối soát 23:59, và khi thông báo kết quả điểm danh): check-in tại thời điểm `<= start_time + 5 phút` là `ON_TIME`; sau `start_time + 5 phút` là đi trễ. Với buổi họp không yêu cầu điểm danh (`require_check_in = false`), việc check-in luôn được đánh giá là `ON_TIME`.
- **FR-007**: Hệ thống MUST chỉ cho phép check-in tự động (`CARD`, `FACE`) trong cửa sổ hợp lệ từ **30 phút trước giờ bắt đầu (`start_time - 30 phút`) đến đúng giờ kết thúc buổi họp (`end_time`)**; mọi yêu cầu check-in tự động sau khi buổi họp đã kết thúc đều phải bị từ chối.
- **FR-008**: Khi ghi nhận check-in đi trễ (sau `start_time + 5 phút`), hệ thống MUST đối soát ngay với đơn `LATE` còn hiệu lực của thành viên cho buổi họp đó: nếu thời điểm check-in không vượt quá giờ dự kiến đến trong đơn thì đánh giá là `LATE_EXCUSED`, ngược lại là `LATE_UNEXCUSED`.
- **FR-009**: Khi thành viên thực hiện check-out, hệ thống MUST chỉ cập nhật thời gian check-out và chuyển `attendance_status` sang `CHECKED_OUT`, đồng thời **giữ nguyên** đánh giá chuyên cần (`ON_TIME`, `LATE_EXCUSED`, hoặc `LATE_UNEXCUSED`) và phương thức điểm danh ban đầu.
- **FR-010**: Hệ thống MUST đảm bảo tính lũy đẳng độc lập cho check-in và check-out: khóa chống trùng lặp của check-in và check-out phải được lưu trữ tách biệt (check-out không ghi đè khóa của check-in); mọi lần check-in lặp (kể cả khi đã ở trạng thái `LATE_EXCUSED` hoặc `LATE_UNEXCUSED`) phải không ghi đè mốc `check_in_at` gốc và không phát lại thông báo điểm danh.
- **FR-011**: Khi xử lý check-out có đính kèm mốc thời gian từ thiết bị ngoại tuyến, hệ thống MUST xác định buổi họp mục tiêu dựa trên mốc thời gian check-out đó thay vì thời điểm máy chủ nhận yêu cầu.
- **FR-012**: Mọi chức năng check-in và check-out đều MUST được bảo vệ bằng cơ chế kiểm tra quyền truy cập hợp lệ, không để lộ điểm cuối không xác thực.
- **FR-013**: Hệ thống tính công suất phòng hiện tại (`CapacityMonitor`) MUST đếm tất cả thành viên đang có `attendance_status = CHECKED_IN` trong ngày hiện tại theo múi giờ Việt Nam (`Asia/Ho_Chi_Minh`), bao gồm cả người đi trễ.

#### C. Quy tắc Đơn phép Liên quan đến Buổi họp (`ABSENCE`, `LATE`, `CHANGE_MEETING`)
- **FR-014**: Hệ thống MUST chặn nộp mới mọi loại đơn liên quan đến buổi họp (`ABSENCE`, `LATE`, `CHANGE_MEETING`) kể từ thời điểm buổi họp bắt đầu (`hiện tại >= start_time`); riêng với `CHANGE_MEETING`, cả buổi họp nguồn lẫn buổi họp đích đều phải chưa bắt đầu.
- **FR-015**: Hệ thống MUST xác thực người nộp đơn đang nằm trong danh sách tham gia của buổi họp liên quan (buổi họp xin vắng/xin trễ, hoặc buổi nguồn của đơn đổi ca) và chưa thực hiện check-in tại buổi họp đó.
- **FR-016**: Hệ thống MUST ngăn chặn việc tồn tại đồng thời nhiều đơn phép buổi họp trùng lặp hoặc xung đột còn hiệu lực cho cùng một người và cùng một buổi họp (ví dụ: không thể vừa có đơn `ABSENCE` vừa có đơn `LATE`, hoặc nhiều đơn cùng loại cho một buổi họp).
- **FR-017**: Với đơn `LATE`, thời gian dự kiến đến MUST lớn hơn giờ bắt đầu (`start_time`) và nhỏ hơn hoặc bằng giờ kết thúc (`end_time`) của buổi họp; việc tạo đơn `LATE` KHÔNG được đổi `attendance_status` khỏi `NOT_CHECKED_IN`.
- **FR-018**: Với đơn `CHANGE_MEETING`, khi chuyển thành viên từ buổi cũ sang buổi mới, hệ thống MUST bảo toàn vai trò (`TRAINER`/`TRAINEE`) của thành viên, kiểm tra số chỗ khả dụng của buổi đích an toàn trước tranh chấp đồng thời, và tự động hủy các đơn `ABSENCE`/`LATE` đang hiệu lực ở buổi cũ.
- **FR-019**: Khi xóa một đơn `ABSENCE` hoặc `LATE`, hệ thống MUST không nuốt lỗi thầm lặng và MUST tính toán lại đánh giá chuyên cần của thành viên dựa trên dữ liệu hiện diện thực tế (`check_in_at` và các đơn còn lại nếu có), không xóa mất dữ liệu đã check-in. Khi xóa đơn `CHANGE_MEETING`, hệ thống MUST chỉ cho phép xóa (và hoàn tác chuyển buổi nếu buổi cũ còn chỗ) khi cả hai buổi đều chưa bắt đầu và thành viên chưa check-in ở buổi mới; ngược lại từ chối xóa.
- **FR-020**: Khi khôi phục bất kỳ đơn phép buổi họp nào từ thùng rác, hệ thống MUST chạy lại toàn bộ bước thẩm định điều kiện hợp lệ (hạn trước `start_time`, không xung đột đơn khác, còn ghế trống nếu là đổi ca) và chỉ cho phép khôi phục kèm đồng bộ trạng thái khi mọi điều kiện đều đạt.

#### D. Chỉnh tay của Admin/Trainer, Tác vụ Đối soát 23:59 & Các Thành phần Phụ thuộc
- **FR-021**: Hệ thống MUST lưu dấu hiệu ghi đè thủ công (manual override) khi Admin/Trainer chỉnh sửa trạng thái tham dự hoặc đánh giá chuyên cần của thành viên.
- **FR-022**: Tác vụ đối soát điểm danh tự động cuối ngày (23:59) MUST:
  - Lọc danh sách buổi họp theo đúng ngày lịch chuẩn của tổ chức (`Asia/Ho_Chi_Minh`), không bị cắt lệch ngày theo UTC.
  - Tôn trọng tuyệt đối mọi bản ghi đã được Admin/Trainer chỉnh tay (không ghi đè trạng thái đã chốt thủ công và không phát sinh vi phạm trái với quyết định thủ công).
  - Với các bản ghi chưa bị ghi đè thủ công: nếu chưa check-in thì chốt `attendance_status = ABSENT` và đánh giá `ABSENT_EXCUSED` (nếu có đơn `ABSENCE` hợp lệ) hoặc `ABSENT_UNEXCUSED` kèm tạo vi phạm; nếu đã check-in nhưng chưa check-out thì tự động chốt `attendance_status = CHECKED_OUT` tại `end_time`, đồng thời giữ/đánh giá `ON_TIME`, `LATE_EXCUSED` hoặc `LATE_UNEXCUSED` kèm tạo vi phạm nếu trễ không phép/vượt giờ xin phép.
  - Quy đổi mọi mốc giờ hiển thị trong nội dung lý do vi phạm (và thông báo cá nhân gửi tới thành viên) theo **múi giờ cá nhân của thành viên bị vi phạm kèm nhãn múi giờ** (ví dụ `16:30 UTC+9` hoặc `14:30 UTC+7`), đồng thời đảm bảo không tạo vi phạm trùng lặp khi tác vụ chạy lại.
- **FR-023**: Thao tác "Điểm danh nhanh" (từng người) và "Điểm danh hàng loạt" (nhiều người trong một thao tác duy nhất) của Admin/Trainer MUST ghi nhận `check_in_method = ADMIN`, đồng bộ nhất quán giữa trạng thái hiển thị ngay lập tức và kết quả đối soát sau đó (không gây phạt oan đi trễ khi Admin đã xác nhận điểm danh đúng giờ).
- **FR-024**: Các quy trình phụ thuộc (thống kê tỷ lệ tham dự buổi họp, nhắc nhở và xử phạt quên đánh giá buổi học 2 chiều, nhắc lịch họp sắp tới, kiểm tra thành viên vắng trong trực nhật) MUST căn cứ vào mô hình 2 thuộc tính mới (`attendance_status` và đánh giá chuyên cần / đơn phép hợp lệ) thay vì suy đoán từ 1 trạng thái hỗn hợp cũ.

#### E. Chuyển đổi Dữ liệu & Triển khai Giao diện Theo Pha
- **FR-025**: Hệ thống MUST cung cấp quy trình chuyển đổi dữ liệu đầy đủ cho toàn bộ bản ghi tham dự hiện có sang mô hình mới (`attendance_status`, đánh giá chuyên cần, `check_in_method`, cờ ghi đè thủ công, khóa chống trùng tách biệt và ràng buộc duy nhất) mà không mất mát dữ liệu lịch sử.
- **FR-026**: Giao diện người dùng (triển khai ở pha sau khi hoàn thiện Backend) MUST hiển thị rõ ràng đồng thời trạng thái hiện diện, đánh giá chuyên cần (hoặc trạng thái đơn phép dự kiến), phương thức điểm danh (`Admin` / `Thẻ` / `Khuôn mặt`) và dấu hiệu đã chỉnh tay; đồng thời cập nhật modal chỉnh sửa trạng thái, nút điểm danh nhanh/hàng loạt, và modal tạo đơn phép khớp hoàn toàn với các quy tắc nghiệp vụ mới.

### Key Entities *(include if feature involves data)*

- **MeetingParticipant (Thành viên tham dự buổi họp)**: Đại diện cho mối quan hệ duy nhất giữa một người dùng và một buổi họp. Chứa vai trò (`TRAINER`/`TRAINEE`), trạng thái hiện diện thực tế (`NOT_CHECKED_IN`, `CHECKED_IN`, `CHECKED_OUT`, `ABSENT`), đánh giá chuyên cần không rỗng (`PENDING`, `ON_TIME`, `LATE_EXCUSED`, `LATE_UNEXCUSED`, `ABSENT_EXCUSED`, `ABSENT_UNEXCUSED`), phương thức điểm danh (`ADMIN`, `CARD`, `FACE`), thời điểm check-in và check-out, ảnh điểm danh, cờ đánh dấu ghi đè thủ công bởi quản trị viên, và hai mã chống trùng lặp riêng biệt cho check-in và check-out.
- **Quy tắc Đánh giá Chuyên cần (Attendance Policy)**: Bộ quy tắc nghiệp vụ trung tâm duy nhất quy định ngưỡng ân hạn đi trễ 5 phút, cửa sổ check-in hợp lệ, tổ hợp trạng thái hợp lệ, quy tắc đối soát với đơn phép và thứ tự ưu tiên ghi đè thủ công của Admin/Trainer.
- **MeetingPermissionRequest (Đơn xin phép liên quan buổi họp)**: Các đơn thuộc nhóm `ABSENCE` (xin vắng), `LATE` (xin đi trễ kèm giờ dự kiến đến), và `CHANGE_MEETING` (đổi từ buổi nguồn sang buổi đích), gắn chặt với ràng buộc hạn nộp trước `start_time`, không trùng/xung đột đơn và vòng đời đồng bộ khi tạo, xóa, khôi phục.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% thành viên nộp đơn xin đi trễ nhưng chưa check-in thực tế hiển thị đúng trạng thái chưa đến (`NOT_CHECKED_IN`), không bị đếm nhầm vào tỷ lệ đã check-in và không bị phạt oan quên đánh giá buổi học (giảm 100% lỗi thống kê và phạt nhầm).
- **SC-002**: 100% các trường hợp check-out sau khi đi trễ vẫn bảo toàn nguyên vẹn đánh giá đi trễ (`LATE_EXCUSED` / `LATE_UNEXCUSED`), và 100% người đang có mặt trong phòng (cả đúng giờ lẫn đi trễ) được phản ánh chính xác trong công suất phòng (`CapacityMonitor`).
- **SC-003**: 0% sai lệch về kết quả đánh giá đi trễ giữa thời điểm check-in thực tế (qua `CARD`, `FACE`, `ADMIN`) và thời điểm tác vụ đối soát tự động 23:59 chạy — thống nhất tuyệt đối theo ngưỡng ân hạn 5 phút.
- **SC-004**: 100% yêu cầu nộp đơn phép buổi họp sau giờ bắt đầu, nộp đơn cho buổi không tham gia, nộp đơn xung đột/trùng lặp, hoặc check-in sau khi buổi họp kết thúc đều bị từ chối nhất quán với thông báo rõ ràng.
- **SC-005**: 100% trường hợp Admin/Trainer chỉnh tay trạng thái (như đánh dấu vắng có phép hoặc đặc cách đi trễ có phép) được bảo toàn sau khi tác vụ đối soát 23:59 chạy và không phát sinh vi phạm tự động trái ý muốn.
- **SC-006**: 100% dữ liệu tham dự lịch sử hiện có được chuyển đổi sang cấu trúc mới thành công mà không mất mốc giờ check-in/check-out hay ảnh minh chứng, và 100% các lượt check-in mới ghi nhận rõ phương thức (`ADMIN`, `CARD`, `FACE`).
- **SC-007**: Quản trị viên có thể điểm danh nhanh hàng loạt cho toàn bộ thành viên chưa đến trong một buổi họp bằng một thao tác duy nhất hoàn tất trong dưới 2 giây thay vì chờ nhiều yêu cầu rời rạc.

## Assumptions

- **Thứ tự triển khai theo pha**: Toàn bộ thay đổi phía hệ thống xử lý nền (mô hình nghiệp vụ, chuyển đổi dữ liệu lịch sử, luồng check-in/out, đơn phép, tác vụ đối soát 23:59 và kiểm thử tự động) được hoàn thiện và xác nhận trước, sau đó mới triển khai đồng bộ toàn bộ giao diện người dùng để đảm bảo hợp đồng dữ liệu ổn định một lần duy nhất.
- **Ngưỡng cửa sổ check-in**: Cửa sổ mở check-in trước giờ họp giữ nguyên là 30 phút trước `start_time` (theo thực tế vận hành hiện tại), nhưng đóng cứng tại `end_time` thay vì kéo dài thêm 30 phút sau khi buổi họp kết thúc.
- **Điểm danh nhanh của Admin/Trainer**: Khi Admin/Trainer bấm "Điểm danh nhanh" hoặc "Điểm danh hàng loạt", mặc định được hiểu là xác nhận thành viên có mặt đúng giờ (`CHECKED_IN` + `ON_TIME`, ghi nhận cờ chỉnh tay và `check_in_method = ADMIN`) để không bị tác vụ 23:59 phạt oan đi trễ nếu giảng viên bấm điểm danh hộ giữa hoặc cuối buổi; nếu muốn ghi nhận đi trễ, giảng viên dùng hộp thoại chỉnh sửa chi tiết.
- **Đơn phép `ABSENCE` khi đã nộp trước buổi họp**: Trong khi buổi họp chưa bắt đầu, thành viên có đơn `ABSENCE` vẫn ở `attendance_status = NOT_CHECKED_IN` kèm dấu hiệu dự kiến `ABSENT_EXCUSED` (để vẫn được trừ khỏi số chỗ chiếm dụng khi tính ghế trống buổi họp và trừ khỏi nhắc lịch họp sắp tới); khi buổi họp kết thúc mà không check-in thì chuyển sang `ABSENT` + `ABSENT_EXCUSED`. Nếu người đó đổi ý và vẫn đến check-in thật thì thực tế hiện diện được ưu tiên (`CHECKED_IN`).
- **Phạm vi kênh giao diện khác**: Tài liệu đặc tả này tập trung trọn gói cho hệ thống xử lý nền và giao diện web quản trị/thành viên; nếu có ứng dụng phụ (như Mini App) tiêu thụ dữ liệu trạng thái thành viên buổi họp, các trường phản hồi sẽ được giữ chuẩn hóa đồng bộ theo hợp đồng dữ liệu chung của hệ thống.
