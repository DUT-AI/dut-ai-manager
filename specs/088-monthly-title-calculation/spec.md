# Feature Specification: Nghiệp vụ Thống kê Hoạt động Tháng & Tính toán Danh hiệu Thành viên

**Feature Branch**: `088-monthly-title-calculation`

**Created**: 2026-12-21

**Status**: Clarified & Ready for Planning

**Input**: User description: "Xây dựng spec về nghiệp vụ thống kê hoạt động tháng và tính toán danh hiệu thành viên trên trang /dashboard/activity-reports"

## Clarifications

### Session 2026-12-21
- Q: Khi bấm **Thống kê & Tính lại danh hiệu**, hệ thống có tự động quy đổi giờ sinh hoạt sang điểm cộng không? → A: Không. Hệ thống **chỉ đọc tổng điểm ròng đang có trong sổ cái `bonus_points`** theo tháng/năm.
- Q: Các vi phạm ngoài điểm danh (`HOMEWORK_OVERDUE`, `DUTY_OVERDUE`, `MEETING_EVAL_OVERDUE`, `MANUAL` / các loại `CHARGE` khác) chỉ cộng vào `violation_count` hay cũng bị trừ điểm trực tiếp vào `total_score`? → A: Vừa cộng vào `violation_count`, vừa **trừ điểm trực tiếp vào `total_score`** theo bảng trọng số chuẩn hóa:
  - `MEETING_ABSENCE`: **-5 điểm / lượt**
  - `HOMEWORK_OVERDUE`: **-3 điểm / lượt**
  - `DUTY_OVERDUE`: **-3 điểm / lượt**
  - `MEETING_LATE`: **-2 điểm / lượt**
  - `MEETING_EVAL_OVERDUE`: **-2 điểm / lượt**
  - `MANUAL` / `LEGACY_IMPORT` / các loại `CHARGE` khác chưa bị gỡ phạt: **-2 điểm / lượt**
- Q: Có cần worker cron tự động chốt thống kê & danh hiệu tháng trước vào đầu tháng mới không? → A: Có. Worker cron tự động chốt thống kê & danh hiệu **tháng liền trước** vào đầu tháng mới (`00:05` ngày `1` hàng tháng theo giờ Việt Nam `Asia/Ho_Chi_Minh`, có cơ chế khóa leader idempotent) **kèm gửi thông báo** cho thành viên và tổng hợp lên kênh Discord.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tính toán lại thống kê tháng & gán danh hiệu cho toàn bộ thành viên (Priority: P1)

Quản trị viên (người có quyền xem báo cáo tổng hợp toàn CLB) mở trang **Báo cáo Hoạt động** (`/dashboard/activity-reports`), chọn một **Tháng/Năm** cụ thể và kích hoạt thao tác **Thống kê & Tính lại danh hiệu**. Hệ thống tổng hợp lại toàn bộ dữ liệu gốc trong tháng đó (giờ tham gia sinh hoạt, điểm cộng ròng hiện có trong sổ cái, tổng điểm phạt từ mọi vi phạm `CHARGE` đang hiệu lực, số lần đi trễ, số lần vắng không phép, tổng số vi phạm đang hiệu lực) theo múi giờ Việt Nam (`Asia/Ho_Chi_Minh`), tính toán và lưu danh hiệu cho từng thành viên đang hoạt động, sau đó trả về kết quả phân bổ danh hiệu và làm mới dữ liệu hiển thị.

**Why this priority**: Đây là lõi nghiệp vụ quyết định tính chính xác của bảng thống kê tháng và danh hiệu thành viên. Nếu thiếu bước tổng hợp và chốt danh hiệu từ dữ liệu gốc, bảng danh hiệu luôn trống hoặc lệch số liệu khi có chỉnh sửa/hoàn tác điểm cộng, gỡ phạt vi phạm hay cập nhật điểm danh.

**Independent Test**: Chuẩn bị dữ liệu tháng cho 4 thành viên đại diện đủ 4 bậc danh hiệu (`Tích cực`, `Bình thường`, `Hoạt động kém`, `Chưa hoạt động`), chạy thao tác **Thống kê & Tính lại danh hiệu** cho tháng đó và xác minh kết quả tổng hợp + danh hiệu được lưu chính xác và đồng nhất trên tất cả màn hình báo cáo.

**Acceptance Scenarios**:

1. **Given** tháng `12/2026` có 4 thành viên đang hoạt động:
   - Thành viên A: 12.5 giờ sinh hoạt, +40 điểm cộng ròng, 1 lần đi trễ (`-2`), 0 lần vắng, tổng 1 vi phạm hiệu lực (`total_score = 40 - 2 = 38 > 30`).
   - Thành viên B: 4.0 giờ sinh hoạt, +50 điểm cộng ròng, 0 lần đi trễ, 0 lần vắng, 3 vi phạm hiệu lực (`HOMEWORK_OVERDUE`, `DUTY_OVERDUE`, `MANUAL`).
   - Thành viên C: 3.0 giờ sinh hoạt, +10 điểm cộng ròng, 0 lần đi trễ, 0 lần vắng, 0 vi phạm (`total_score = 10 <= 30`).
   - Thành viên D: 0 giờ sinh hoạt, 0 điểm cộng, 0 đi trễ, 0 vắng, 0 vi phạm.
   **When** quản trị viên chọn tháng `12/2026` và bấm **Thống kê & Tính lại danh hiệu**,
   **Then** hệ thống cập nhật thống kê tháng và gán danh hiệu lần lượt: A = **Tích cực**, B = **Hoạt động kém**, C = **Bình thường**, D = **Chưa hoạt động**, đồng thời hiển thị thông báo tổng kết số thành viên đã xử lý và số lượng từng danh hiệu.
2. **Given** thành viên A có 1 bút toán điểm cộng (+10) đã bị hoàn tác (-10) và 1 vi phạm đã được gỡ phạt (`WAIVER`) trong tháng, **When** chạy tính lại tháng đó, **Then** điểm cộng đã hoàn tác và vi phạm đã gỡ phạt không còn ảnh hưởng tới `total_bonus_points`, `violation_count`, `violation_penalty_points`, `late_count`, `absent_count` và danh hiệu mới.
3. **Given** quản trị viên chạy **Thống kê & Tính lại danh hiệu** nhiều lần liên tiếp cho cùng một tháng khi dữ liệu gốc không đổi, **When** mỗi lần chạy hoàn tất, **Then** kết quả mang tính lũy đẳng (idempotent): không tạo bản ghi trùng lặp và giữ nguyên số liệu + danh hiệu.
4. **Given** người dùng không có quyền quản trị báo cáo tổng hợp (`report:read_all`), **When** gửi yêu cầu tính lại thống kê tháng, **Then** hệ thống từ chối thực thi và nút thao tác không hiển thị trên giao diện.

---

### User Story 2 - Xem bảng Chi tiết tham gia hoạt động đồng nhất với sổ cái thực tế (Priority: P1)

Quản trị viên xem tab **Chi tiết** trên `/dashboard/activity-reports` theo **Tháng/Năm** đã chọn để đánh giá mức độ tham gia của từng thành viên: số buổi tham gia, tổng giờ sinh hoạt, tỉ lệ đúng giờ, tần suất theo tuần, chuỗi tham gia liên tiếp (streak), điểm cộng ròng, điểm trừ vi phạm và điểm tổng.

**Why this priority**: Tab Chi tiết là nơi đối chiếu số liệu chi tiết của từng thành viên; số liệu ở đây bắt buộc phải khớp với sổ cái điểm cộng, sổ cái vi phạm và bảng danh hiệu để tránh mâu thuẫn khi giải trình với thành viên.

**Independent Test**: Chọn một tháng có thành viên có cả giờ sinh hoạt, điểm cộng thủ công, đi trễ và vi phạm bài tập; mở tab **Chi tiết** và đối chiếu từng chỉ số với dữ liệu gốc.

**Acceptance Scenarios**:

1. **Given** thành viên tham gia 1 buổi sinh hoạt dài 1.5 giờ và được cộng 15 điểm thưởng trong sổ cái `bonus_points` của tháng, **When** xem tab **Chi tiết**, **Then** cột **Giờ hoạt động** hiển thị `1.5h`, cột **Điểm cộng** hiển thị `+15` (chỉ đọc từ sổ cái, không quy đổi từ số giờ).
2. **Given** tháng có 5 tuần lịch ISO và thành viên chỉ tham gia sinh hoạt ở 1 tuần duy nhất, **When** tính tần suất theo tuần (`weekly_frequency`), **Then** hệ thống chia cho đúng tổng số tuần thực tế của tháng (`1 / 5 = 0.20`), không chia cho số tuần thành viên có mặt.
3. **Given** thành viên có 1 buổi hoàn tất check-in/check-out nhưng có 2 vi phạm `MEETING_LATE` (`2 × -2 = -4`) và 1 vi phạm `HOMEWORK_OVERDUE` (`-3`) chưa gỡ, **When** xem tab **Chi tiết**, **Then** tỉ lệ đúng giờ (`on_time_rate`) bị chặn ở `0%` (không âm), tổng số vi phạm hiệu lực (`violation_count`) là `3`, tổng điểm trừ là `-7` (`4 + 3`).
4. **Given** thành viên check-in lúc `00:30` giờ Việt Nam ngày `01/12` (tức `17:30` UTC ngày `30/11`), **When** thống kê tháng `12`, **Then** buổi này được tính vào tháng `12` và ngày check-in trong chuỗi streak được xác định theo `Asia/Ho_Chi_Minh`.

---

### User Story 3 - Xem bảng xếp hạng Danh hiệu tháng & huy hiệu danh hiệu hiện tại (Priority: P2)

Quản trị viên xem tab **Danh hiệu** theo **Tháng/Năm** đã chọn để theo dõi thứ hạng thành viên theo bậc danh hiệu và điểm tổng. Thành viên xem hồ sơ cá nhân thấy huy hiệu danh hiệu hiện tại (danh hiệu của tháng liền trước đã chốt).

**Why this priority**: Cung cấp cơ chế vinh danh minh bạch, giúp thành viên và ban chủ nhiệm nhìn rõ kết quả đánh giá theo từng tháng.

**Independent Test**: Sau khi chốt thống kê tháng, mở tab **Danh hiệu** và kiểm tra thứ tự sắp xếp 4 bậc danh hiệu, giờ hoạt động, điểm tổng ròng (kể cả giá trị âm/0/dương), số vi phạm và trạng thái trống khi tháng chưa được thống kê.

**Acceptance Scenarios**:

1. **Given** tháng đã được thống kê cho nhiều thành viên thuộc cả 4 danh hiệu, **When** mở tab **Danh hiệu**, **Then** danh sách được sắp xếp theo thứ tự bậc danh hiệu: `Tích cực` → `Bình thường` → `Hoạt động kém` → `Chưa hoạt động`; trong cùng bậc danh hiệu sắp xếp theo **Điểm tổng** giảm dần, tiếp theo theo tên thành viên tăng dần.
2. **Given** một tháng chưa từng được chạy thống kê, **When** quản trị viên chọn tháng đó ở tab **Danh hiệu**, **Then** hệ thống hiển thị thông báo rõ ràng hướng dẫn bấm **Thống kê & Tính lại danh hiệu** để tổng hợp dữ liệu.
3. **Given** thành viên có điểm tổng ròng âm (ví dụ `-5`), **When** hiển thị ở tab **Danh hiệu**, **Then** hệ thống hiển thị `-5` với nhãn màu cảnh báo (không hiển thị sai định dạng `+-5`).

---

### User Story 4 - Tự động chốt danh hiệu đầu tháng & gửi thông báo (Priority: P2)

Vào `00:05` ngày `1` hàng tháng theo giờ Việt Nam (`Asia/Ho_Chi_Minh`), worker cron tự động chốt thống kê và danh hiệu cho **tháng liền trước**, gửi thông báo kết quả danh hiệu tới từng thành viên đang hoạt động và gửi thông báo tổng kết phân bổ danh hiệu lên kênh Discord của CLB.

**Why this priority**: Đảm bảo danh hiệu tháng trước luôn được chốt đúng hạn mà không phụ thuộc vào thao tác thủ công của quản trị viên, đồng thời tăng tính minh bạch và động lực sinh hoạt cho thành viên.

**Independent Test**: Giả lập chạy job chốt danh hiệu tháng trước với 2 worker đồng thời; xác minh chỉ 1 lần chạy thực thi (khóa leader), bảng `monthly_user_stats` được cập nhật đầy đủ, mỗi thành viên active nhận thông báo kết quả đúng danh hiệu và kênh Discord nhận 1 bản tổng kết duy nhất.

**Acceptance Scenarios**:

1. **Given** sang ngày `01/01/2027` lúc `00:05` (`Asia/Ho_Chi_Minh`), **When** worker cron chạy job chốt danh hiệu tháng, **Then** hệ thống tính toán và lưu thống kê + danh hiệu cho **tháng `12/2026`** bằng cùng công thức SSOT như nút tính lại thủ công.
2. **Given** job đã hoàn tất tính toán cho tháng `12/2026`, **When** bước gửi thông báo chạy, **Then** mỗi thành viên active nhận thông báo nêu rõ danh hiệu tháng `12/2026` (kèm giờ hoạt động, điểm tổng ròng và số vi phạm), và kênh Discord CLB nhận 1 thông báo tổng kết phân bổ 4 bậc danh hiệu.
3. **Given** có nhiều instance worker cùng hoạt động lúc `00:05`, **When** lịch cron kích hoạt, **Then** chỉ 1 worker giữ được khóa leader được phép chạy chốt và gửi thông báo (không gửi trùng lặp).

---

### User Story 5 - Chuyển đổi Tháng/Năm đồng bộ trên toàn trang Báo cáo Hoạt động (Priority: P2)

Quản trị viên có thể đổi **Tháng/Năm** một lần duy nhất trên thanh tiêu đề của `/dashboard/activity-reports` và toàn bộ 3 tab (**Chi tiết**, **Danh hiệu**, **Xu hướng hoạt động**) cùng nút **Thống kê & Tính lại danh hiệu** đều hoạt động đồng bộ trên đúng tháng đang chọn.

**Why this priority**: Cho phép tra cứu lịch sử và chốt lại dữ liệu cho tháng trước mà không bị khóa cứng vào tháng hiện tại.

**Independent Test**: Đổi bộ chọn tháng từ tháng hiện tại sang tháng trước; kiểm tra cả 3 tab đều tải lại đúng dữ liệu của tháng trước và bấm **Thống kê & Tính lại danh hiệu** chỉ tác động lên tháng đang chọn.

**Acceptance Scenarios**:

1. **Given** đang ở tháng `12/2026`, **When** quản trị viên đổi bộ chọn sang `11/2026`, **Then** tab đang mở lập tức tải dữ liệu tháng `11/2026`, và khi chuyển sang các tab khác cũng dùng tháng `11/2026`.
2. **Given** quản trị viên đang chọn tháng `11/2026` và bấm **Thống kê & Tính lại danh hiệu**, **When** hộp xác nhận hiện ra và người dùng đồng ý, **Then** hệ thống chỉ tính lại tháng `11/2026` và tự động làm mới tab đang xem.

---

### Edge Cases

- **Buổi sinh hoạt chưa check-out hoặc `check_out_at < check_in_at`**: Các lượt thiếu `check_in_at` hoặc `check_out_at` không cộng vào `total_activity_hours`; trường hợp bất thường `check_out_at < check_in_at` được kẹp về `0.0` giờ (không sinh giờ âm).
- **Thành viên bị xóa mềm hoặc ngưng hoạt động (`is_deleted = true` hoặc `status != ACTIVE`)**: Không được tính vào danh sách tổng hợp mới khi chạy **Thống kê & Tính lại danh hiệu** và không hiển thị trên bảng xếp hạng hiện hành.
- **Thành viên mới gia nhập trong tháng, chưa có hoạt động nào**: Có đủ 5 chỉ số bằng `0` → nhận danh hiệu **Chưa hoạt động** (không bị xếp nhầm vào **Hoạt động kém** hay **Bình thường**).
- **Điểm cộng bằng `0` nhưng vẫn có giờ sinh hoạt > 0 và 0 vi phạm**: Không bị xếp **Chưa hoạt động**; nhận danh hiệu **Bình thường**.
- **Biên ngưỡng `Tích cực`**: Thành viên có `violation_count < 3` và `total_score == 30` nhận **Bình thường**; chỉ khi `total_score > 30` (từ `31` trở lên) mới nhận **Tích cực**.
- **Biên ngưỡng `Hoạt động kém`**: Thành viên có `violation_count >= 3` nhận **Hoạt động kém** ngay cả khi `total_score > 30` (quy tắc vi phạm ưu tiên cao hơn điểm số).
- **Ranh giới cuối tháng / đầu tháng theo múi giờ**: Mọi mốc thời gian (`check_in_at`, `bonus_points.date`, `violations.date`) được quy đổi sang `Asia/Ho_Chi_Minh` trước khi tách `month` và `year` để không bị nhảy tháng ở khung `00:00–06:59` giờ Việt Nam.
- **Tháng/Năm không hợp lệ**: Tháng ngoài khoảng `1..12` hoặc năm ngoài khoảng hợp lệ (`2000..2100`) phải bị từ chối với lỗi nghiệp vụ rõ ràng.
- **Vi phạm đã gỡ phạt (`WAIVER`)**: Không tính vào `violation_count` và không bị trừ vào `violation_penalty_points`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST xác định tập đối tượng được thống kê trong một tháng là toàn bộ thành viên đang hoạt động (`status = ACTIVE` và chưa bị xóa mềm).
- **FR-002**: Hệ thống MUST chuẩn hóa mọi phép lọc theo tháng/năm của giờ tham gia sinh hoạt, điểm cộng và vi phạm về múi giờ `Asia/Ho_Chi_Minh`.
- **FR-003**: Hệ thống MUST tổng hợp các chỉ số cơ sở cho từng thành viên trong `(month, year)` từ nguồn dữ liệu gốc (SSOT):
  - `total_activity_hours`: Tổng số giờ từ các lượt tham gia buổi sinh hoạt có đủ `check_in_at` và `check_out_at` (kẹp tối thiểu `0.0`, làm tròn 2 chữ số thập phân).
  - `total_bonus_points`: Tổng điểm thưởng ròng hiện có từ sổ cái `bonus_points` trong tháng (đã khấu trừ các bút toán hoàn tác).
  - `violation_count`: Tổng số vi phạm đang hiệu lực trong tháng (đã trừ các lượt được gỡ phạt `WAIVER`, kẹp tối thiểu `0`).
  - `late_count`: Số vi phạm đi trễ buổi sinh hoạt (`MEETING_LATE`) đang hiệu lực (chưa bị gỡ phạt) trong tháng.
  - `absent_count`: Số vi phạm vắng mặt buổi sinh hoạt (`MEETING_ABSENCE`) đang hiệu lực (chưa bị gỡ phạt) trong tháng.
  - `violation_penalty_points`: Tổng điểm phạt của **tất cả** các vi phạm `CHARGE` đang hiệu lực (chưa có `WAIVER` đối ứng) trong tháng theo bảng trọng số tại **FR-006**.
- **FR-004**: Hệ thống MUST áp dụng thống nhất công thức điểm tổng và phân loại 4 bậc danh hiệu:
  - Nếu `total_activity_hours == 0`, `total_bonus_points == 0`, `late_count == 0`, `absent_count == 0`, `violation_count == 0` → **Chưa hoạt động**.
  - Ngược lại, tính `total_score = total_bonus_points - violation_penalty_points`.
  - Nếu `violation_count >= 3` → **Hoạt động kém**.
  - Else nếu `total_score > 30` → **Tích cực**.
  - Else → **Bình thường**.
- **FR-005**: Khi thực hiện **Thống kê & Tính lại danh hiệu** (thủ công hoặc qua cron), hệ thống MUST **chỉ đọc tổng điểm thưởng ròng đang có trong sổ cái `bonus_points`**, tuyệt đối **không** tự động quy đổi giờ sinh hoạt sang điểm cộng và không tạo thêm bút toán mới vào `bonus_points`.
- **FR-006**: Mọi bản ghi vi phạm `CHARGE` đang hiệu lực (chưa có `WAIVER` đối ứng) trong tháng MUST vừa cộng vào `violation_count`, vừa trừ điểm trực tiếp vào `total_score` theo bảng trọng số duy nhất (SSOT):
  - `MEETING_ABSENCE` (vắng buổi sinh hoạt): **-5 điểm / lượt**
  - `HOMEWORK_OVERDUE` (quá hạn bài tập): **-3 điểm / lượt**
  - `DUTY_OVERDUE` (quá hạn trực nhật): **-3 điểm / lượt**
  - `MEETING_LATE` (đi trễ buổi sinh hoạt): **-2 điểm / lượt**
  - `MEETING_EVAL_OVERDUE` (quá hạn đánh giá buổi sinh hoạt): **-2 điểm / lượt**
  - `MANUAL`, `LEGACY_IMPORT` hoặc các `source_type` `CHARGE` khác: **-2 điểm / lượt**
- **FR-007**: Hệ thống MUST cung cấp thao tác **Thống kê & Tính lại danh hiệu** theo `(month, year)` chỉ dành cho vai trò có quyền quản trị báo cáo tổng hợp (`report:read_all`), lưu kết quả nguyên tử (UPSERT idempotent) và trả về số thành viên đã xử lý cùng phân bổ theo 4 bậc danh hiệu.
- **FR-008**: Hệ thống MUST vận hành **worker cron tự động** chạy vào `00:05` ngày `1` hàng tháng theo múi giờ `Asia/Ho_Chi_Minh` (sử dụng khóa leader đảm bảo chỉ 1 instance thực thi) để:
  1. Tự động tổng hợp thống kê và chốt danh hiệu cho **tháng liền trước** bằng cùng một logic SSOT như nút tính lại thủ công.
  2. Gửi thông báo kết quả danh hiệu tháng tới từng thành viên đang hoạt động (in-app / kênh cá nhân đã cấu hình).
  3. Gửi thông báo tổng kết phân bổ danh hiệu tháng (tổng số thành viên, số lượng từng bậc `Tích cực` / `Bình thường` / `Hoạt động kém` / `Chưa hoạt động`) tới kênh Discord CLB đã cấu hình.
- **FR-009**: Bảng **Chi tiết** tham gia hoạt động MUST hiển thị số liệu khớp 100% với sổ cái điểm cộng thực tế, số tuần ISO thực tế của tháng, tổng vi phạm đang hiệu lực, tổng điểm phạt theo **FR-006** và tỉ lệ đúng giờ không âm.
- **FR-010**: Bảng **Danh hiệu** MUST hiển thị đầy đủ bậc danh hiệu, giờ hoạt động, điểm tổng ròng (hỗ trợ cả âm/0/dương), số vi phạm và sắp xếp theo thứ tự bậc danh hiệu (`Tích cực` → `Bình thường` → `Hoạt động kém` → `Chưa hoạt động`), sau đó theo điểm tổng giảm dần.
- **FR-011**: Trang `/dashboard/activity-reports` MUST cho phép chọn **Tháng/Năm** dùng chung cho cả 3 tab (**Chi tiết**, **Danh hiệu**, **Xu hướng hoạt động**) và tự động tải lại dữ liệu ngay sau khi tính lại thành công.

### Key Entities *(include if feature involves data)*

- **MonthlyUserStats (Thống kê & Danh hiệu tháng của thành viên)**: Bản ghi duy nhất theo `(user_id, month, year)`, lưu trữ `total_activity_hours`, `total_bonus_points`, `late_count`, `absent_count`, `violation_count`, `violation_penalty_points` (hoặc tính đồng nhất từ sổ cái vi phạm), `assigned_title` và dấu thời gian cập nhật.
- **MeetingParticipant (Lượt điểm danh sinh hoạt)**: Nguồn tính `total_activity_hours`, số buổi tham gia, tần suất tuần và chuỗi tham gia liên tiếp dựa trên `check_in_at` và `check_out_at`.
- **BonusPointLedger (Sổ cái điểm cộng)**: Nguồn append-only tính `total_bonus_points` ròng theo tháng (bao gồm cả bút toán cộng và bút toán hoàn tác).
- **ViolationLedger (Sổ cái vi phạm)**: Nguồn append-only tính `violation_count` hiệu lực, đếm `late_count` (`MEETING_LATE`), `absent_count` (`MEETING_ABSENCE`) và tính `violation_penalty_points` cho mọi vi phạm `CHARGE` chưa có `WAIVER` đối ứng.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% thành viên đang hoạt động trong tháng mục tiêu được gán đúng 1 trong 4 bậc danh hiệu sau khi chạy **Thống kê & Tính lại danh hiệu** (không còn bản ghi `assigned_title = NULL`).
- **SC-002**: 0% sai lệch về `total_bonus_points`, `violation_count`, `violation_penalty_points`, `total_points` và `total_hours` giữa tab **Chi tiết** và tab **Danh hiệu** của cùng một tháng sau khi tính lại.
- **SC-003**: Chạy lại thao tác **Thống kê & Tính lại danh hiệu** nhiều lần liên tiếp trên cùng tập dữ liệu gốc cho ra kết quả giống hệt nhau 100% (idempotent) và không tạo bản ghi trùng lặp.
- **SC-004**: Quản trị viên có thể chọn bất kỳ tháng nào và hoàn tất việc tính lại + xem kết quả cập nhật trên `/dashboard/activity-reports` trong dưới 5 giây cho quy mô CLB hiện tại.
- **SC-005**: 100% yêu cầu tính lại thống kê từ tài khoản không có quyền `report:read_all` bị từ chối.
- **SC-006**: Job cron chốt danh hiệu đầu tháng chạy đúng 1 lần duy nhất dù triển khai nhiều worker instance, hoàn tất cập nhật danh hiệu và phát thông báo tới thành viên & Discord.

## Assumptions

- Danh hiệu hiện tại hiển thị trên hồ sơ cá nhân thành viên (`current-title`) là danh hiệu đã chốt của **tháng liền trước** theo giờ Việt Nam (`Asia/Ho_Chi_Minh`).
- Quyền thực thi thao tác **Thống kê & Tính lại danh hiệu** dùng lại quyền `report:read_all` hiện có của hệ thống RBAC (không cần tách thêm mã quyền mới trong phiên bản đầu).
- Sổ cái `bonus_points` và `violations` đã tuân thủ mô hình append-only (cộng/hoàn tác và phạt/gỡ phạt), nên tổng hợp theo tháng luôn phản ánh trạng thái mới nhất sau các điều chỉnh.
- Tất cả 3 điểm nghiệp vụ trước đây (nguồn `bonus_points`, hệ số phạt vi phạm ngoài điểm danh, cron chốt danh hiệu + thông báo đầu tháng) đã được chốt trong phiên làm rõ `2026-12-21`.
- **Lưu ý đồng bộ code hiện hành**: Bản triển khai ban đầu ở `backend/app/report/infrastructure/monthly_stats_recalculator.py` và `ParticipationReadModel` hiện đang trừ điểm phạt theo công thức cũ (`2 * late_count + 5 * absent_count`) và chưa có worker cron + thông báo chốt tháng. Khi chuyển sang bước `/speckit-plan` / `/speckit-tasks` / `/speckit-implement`, cần cập nhật công thức phạt toàn bộ vi phạm `CHARGE` theo **FR-006** và bổ sung cron job chốt tháng + gửi thông báo theo **FR-008**.
