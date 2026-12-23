# Đặc tả Tính năng: Chuẩn hóa Hệ thống Phân quyền (Code-first Permission Catalog & Dynamic Role CRUD)

**Nhánh tính năng**: `086-rbac-permission-catalog`

**Ngày tạo**: 2026-12-19

**Trạng thái**: Draft

**Đầu vào**: Yêu cầu của người dùng: "Hiện tại logic phân quyền bị lặp đi lặp lại rất nhiều (`_is_admin`, `has_any_role`, `is_manager`...). Hệ thống phân role bằng dữ liệu trong DB và gán quyền vào role. Chỉnh sửa lại phần phân quyền theo hướng chuyên nghiệp: CRUD role động trong DB (với cờ `is_system` và `is_superuser`), quyền định nghĩa sẵn trong code và tự động đồng bộ vào DB khi chạy Docker."

## Kịch bản Người dùng & Kiểm thử *(bắt buộc)*

### Câu chuyện Người dùng 1 - Đồng bộ Danh mục Quyền từ Mã nguồn khi Khởi chạy Hệ thống (Ưu tiên: P1)

Với tư cách là người vận hành hệ thống (DevOps/Quản trị kỹ thuật), khi tôi triển khai hoặc khởi động lại hệ thống trong môi trường container, danh mục quyền hạn (Permission Catalog) định nghĩa sẵn trong mã nguồn phải được tự động đồng bộ vào cơ sở dữ liệu một cách an toàn và nhất quán, đồng thời đảm bảo các vai trò nền tảng mặc định luôn tồn tại mà không cần thao tác thủ công.

**Lý do ưu tiên**: Đây là nền móng giúp mọi quyền mới phát sinh từ tính năng mới lập tức sẵn sàng để gán cho các vai trò mà không bao giờ xảy ra lệch pha giữa mã nguồn và cơ sở dữ liệu.

**Kiểm thử độc lập**: Có thể kiểm thử độc lập bằng cách chạy lệnh đồng bộ trên cơ sở dữ liệu trống và trên cơ sở dữ liệu đã có dữ liệu cũ, sau đó đối chiếu danh sách quyền và vai trò nền tảng trong cơ sở dữ liệu khớp 100% với danh mục chuẩn; chạy lặp lại nhiều lần không gây lỗi trùng lặp hay mất gán quyền của các vai trò đang hoạt động.

**Kịch bản nghiệm thu**:

1. **Cho trước** cơ sở dữ liệu chưa có quyền nào hoặc còn thiếu các quyền mới được bổ sung, **Khi** quy trình đồng bộ tự động chạy lúc khởi động hệ thống, **Thì** toàn bộ quyền trong danh mục chuẩn (kèm mã quyền, nhóm phân hệ, mô tả) được tạo mới hoặc cập nhật đầy đủ vào cơ sở dữ liệu.
2. **Cho trước** hệ thống đã đồng bộ quyền từ trước và đang có các vai trò tùy chỉnh được gán quyền, **Khi** quy trình đồng bộ chạy lại ở lần triển khai tiếp theo (hoặc chạy đồng thời khi khởi động nhiều tiến trình), **Thì** thao tác diễn ra an toàn, không tạo bản ghi trùng lặp và giữ nguyên các quyền hợp lệ đang gán cho vai trò hiện có.
3. **Cho trước** vai trò quản trị tối cao (`superadmin`) hoặc vai trò thành viên mặc định (`member`) chưa tồn tại hoặc thiếu cờ bảo vệ, **Khi** quy trình đồng bộ chạy xong, **Thì** các vai trò nền tảng này tồn tại đầy đủ với đúng cờ hệ thống và cờ toàn quyền tương ứng.

---

### Câu chuyện Người dùng 2 - Quản lý Vai trò Động (CRUD Role) & Bảo vệ Vai trò Nền tảng (Ưu tiên: P1)

Với tư cách là Quản trị viên hệ thống, tôi muốn tự do tạo mới, chỉnh sửa tên/mô tả, xóa các vai trò tùy chỉnh (ví dụ: "Ban Trực Nhật", "Thủ Quỹ", "Phó Chủ Nhiệm") và chọn các quyền hạn từ danh mục có sẵn (nhóm theo từng phân hệ) để gán cho vai trò đó, đồng thời được hệ thống bảo vệ không cho xóa nhầm vai trò nền tảng hay tự ý tạo vai trò toàn quyền trái phép.

**Lý do ưu tiên**: Cho phép tổ chức linh hoạt cơ cấu nhân sự và phân quyền theo thực tế vận hành mà không cần sửa mã nguồn hay triển khai lại hệ thống.

**Kiểm thử độc lập**: Có thể kiểm thử độc lập bằng cách tạo một vai trò tùy chỉnh, gán một tập quyền cụ thể, gán vai trò đó cho một tài khoản thành viên và xác minh tài khoản đó thực thi được đúng các thao tác được cấp quyền; đồng thời kiểm tra việc xóa/sửa mã vai trò hệ thống hoặc tạo vai trò toàn quyền đều bị từ chối.

**Kịch bản nghiệm thu**:

1. **Cho trước** Quản trị viên có quyền quản lý vai trò, **Khi** tạo vai trò mới `"Ban Trực Nhật"` và gán quyền quản lý trực nhật, **Thì** vai trò được lưu thành công và bất kỳ thành viên nào được gán vai trò này đều có thể thực hiện các thao tác quản lý trực nhật ngay lập tức mà không cần có tên vai trò `"admin"` hay `"hr"`.
2. **Cho trước** một vai trò nền tảng được đánh dấu là vai trò hệ thống (`is_system = true`, ví dụ `superadmin` hoặc `member`), **Khi** Quản trị viên cố gắng xóa vai trò đó hoặc thay đổi mã định danh của nó, **Thì** hệ thống từ chối và trả về thông báo lỗi rõ ràng.
3. **Cho trước** Quản trị viên tạo hoặc cập nhật vai trò thông qua giao diện quản lý vai trò thông thường, **Khi** cố gắng bật trạng thái toàn quyền (`is_superuser = true`), **Thì** hệ thống từ chối hoặc bỏ qua để ngăn chặn leo thang đặc quyền.
4. **Cho trước** Quản trị viên xem danh mục quyền để gán cho vai trò, **Khi** cố gắng tạo mới, chỉnh sửa hoặc xóa một quyền trong danh mục thông qua giao diện quản trị, **Thì** các thao tác chỉnh sửa danh mục quyền không tồn tại (danh mục quyền chỉ cho phép đọc).

---

### Câu chuyện Người dùng 3 - Thực thi Phân quyền Thống nhất theo Quyền hạn & Phạm vi Tài nguyên (Ưu tiên: P1)

Với tư cách là người dùng hệ thống (thành viên thường, quản lý bộ phận, hoặc quản trị viên tối cao), mọi yêu cầu truy cập dữ liệu hoặc thực hiện thao tác trên các phân hệ (trực nhật, vi phạm, điểm thưởng, đơn xin phép, buổi sinh hoạt, bài tập, hóa đơn, chi tiêu, báo cáo) phải được đánh giá thống nhất chỉ dựa trên **quyền hạn được cấp**, **cờ toàn quyền** và **quyền sở hữu tài nguyên**, hoàn toàn không phụ thuộc vào tên gọi của vai trò.

**Lý do ưu tiên**: Loại bỏ hoàn toàn sự trùng lặp và mâu thuẫn của hàng loạt đoạn kiểm tra tên vai trò rải rác, đảm bảo phân quyền nhất quán và dễ bảo trì lâu dài.

**Kiểm thử độc lập**: Có thể kiểm thử độc lập bằng cách kiểm tra các kịch bản truy cập dữ liệu của chính mình so với dữ liệu của người khác với 3 nhóm tài khoản: (a) Thành viên không có quyền quản lý, (b) Vai trò tùy chỉnh có quyền quản lý phân hệ cụ thể, (c) Tài khoản mang vai trò toàn quyền (`is_superuser = true`).

**Kịch bản nghiệm thu**:

1. **Cho trước** một người dùng mang vai trò toàn quyền (`is_superuser = true`), **Khi** người dùng truy cập bất kỳ tính năng nào (kể cả quyền mới vừa được thêm vào hệ thống mà chưa gán thủ công), **Thì** hệ thống cho phép truy cập.
2. **Cho trước** một thành viên thường không có quyền xem toàn bộ vi phạm/điểm thưởng/đơn xin phép, **Khi** người dùng xem dữ liệu của chính mình, **Thì** hệ thống cho phép; **Khi** người dùng cố xem hoặc thao tác lên dữ liệu của thành viên khác, **Thì** hệ thống từ chối với lỗi không có quyền.
3. **Cho trước** một người dùng mang vai trò tùy chỉnh tên bất kỳ (ví dụ `"Ban Kiểm Tra"`) nhưng được gán quyền xem toàn bộ vi phạm hoặc quản lý trực nhật, **Khi** người dùng thực hiện thao tác quản lý trên phân hệ đó, **Thì** hệ thống cho phép dù tên vai trò không nằm trong danh sách tên cũ như `"admin"`, `"hr"`, hay `"manager"`.
4. **Cho trước** một người dùng có tên vai trò là `"hr"` hoặc `"leader"` nhưng đã bị Quản trị viên gỡ bỏ quyền quản lý trực nhật, **Khi** người dùng cố nộp hộ minh chứng trực nhật cho người khác, **Thì** hệ thống từ chối.

---

### Câu chuyện Người dùng 4 - Bảo toàn Quyền Hiện hành khi Chuyển đổi Dữ liệu (Ưu tiên: P2)

Với tư cách là Quản trị viên đang vận hành hệ thống thật, khi nâng cấp lên cơ chế phân quyền mới, các tài khoản quản trị và thành viên hiện có phải tiếp tục hoạt động trơn tru không bị mất quyền đột ngột sau khi triển khai.

**Lý do ưu tiên**: Đảm bảo quá trình chuyển đổi không làm gián đoạn hoạt động thực tế của câu lạc bộ/tổ chức.

**Kiểm thử độc lập**: Chạy kịch bản nâng cấp trên dữ liệu hiện có (gồm các vai trò cũ như `admin`/`superadmin`, `member`, `leader`...) và xác minh các tài khoản cũ vẫn đăng nhập và sử dụng được các chức năng tương ứng theo cơ chế mới.

**Kịch bản nghiệm thu**:

1. **Cho trước** cơ sở dữ liệu hiện có chứa các vai trò cũ (`admin` / `superadmin`, `member`...), **Khi** áp dụng bản nâng cấp và chạy quy trình đồng bộ quyền, **Thì** vai trò quản trị tối cao hiện có được tự động đánh dấu `is_system = true` và `is_superuser = true`, vai trò thành viên mặc định được đánh dấu `is_system = true` và `is_superuser = false`.
2. **Cho trước** các vai trò trung gian hiện có đã được gán các quyền cũ (như `duty:update`, `violation:read`...), **Khi** hoàn tất nâng cấp, **Thì** các quyền tương ứng được ánh xạ hợp lý sang danh mục quyền mới để không làm mất quyền đang sử dụng của nhân sự.

---

### Các Trường hợp Biên (Edge Cases)

- **Người dùng có nhiều vai trò cùng lúc**: Quyền thực tế của người dùng là phép hợp (union) tất cả các quyền từ mọi vai trò mà người dùng đang sở hữu; nếu bất kỳ vai trò nào có `is_superuser = true` thì người dùng có trạng thái toàn quyền.
- **Tài khoản dịch vụ (API Key) gắn với vai trò**: Khóa API gắn với một vai trò phải kế thừa chính xác danh sách quyền và trạng thái `is_superuser` của vai trò đó, không tự động có quyền cao hơn.
- **Thu hồi hoặc thay đổi quyền của vai trò đang được sử dụng**: Khi Quản trị viên cập nhật quyền của một vai trò hoặc đổi vai trò của người dùng, thay đổi phải có hiệu lực ngay ở các yêu cầu tiếp theo của người dùng đó.
- **Xóa vai trò tùy chỉnh đang có người dùng sở hữu**: Hệ thống phải xử lý an toàn (ngăn xóa nếu đang có người dùng/API Key gắn với vai trò đó, hoặc thông báo rõ ràng cho Quản trị viên trước khi xóa) để không để lại dữ liệu mồ côi.
- **Chạy đồng bộ quyền song song từ nhiều container**: Khi nhiều instance khởi động cùng lúc, quy trình đồng bộ phải chống tranh chấp (idempotent / an toàn đồng thời) và không làm crash tiến trình khởi động.
- **Quyền cũ trong cơ sở dữ liệu không còn tồn tại trong mã nguồn**: Quy trình đồng bộ tự động xóa hẳn các quyền lỗi thời khỏi cơ sở dữ liệu cùng toàn bộ liên kết gán với các vai trò, đảm bảo cơ sở dữ liệu luôn sạch và khớp 100% với Danh mục Quyền trong mã nguồn.

## Yêu cầu *(bắt buộc)*

### Yêu cầu Chức năng

- **FR-001**: Hệ thống PHẢI duy trì một Danh mục Quyền (Permission Catalog) tập trung, bất biến trong mã nguồn làm nguồn chân lý duy nhất cho mọi mã quyền, phân hệ sở hữu và mô tả nghiệp vụ của quyền.
- **FR-002**: Danh mục Quyền PHẢI phân biệt rõ ràng giữa quyền thao tác trên tài nguyên cá nhân và quyền quản lý/xem toàn bộ tài nguyên (ví dụ: xem/quản lý toàn bộ trực nhật, vi phạm, điểm thưởng, đơn xin phép, buổi sinh hoạt, bài tập, hóa đơn, chi tiêu, báo cáo) để loại bỏ hoàn toàn nhu cầu ghép nhiều quyền lẻ hoặc kiểm tra tên vai trò.
- **FR-003**: Hệ thống PHẢI cung cấp quy trình đồng bộ danh mục quyền tự động (idempotent) có thể thực thi trong quá trình khởi chạy container, tự động thêm quyền mới, cập nhật mô tả/phân hệ quyền đã đổi, và đảm bảo các vai trò nền tảng mặc định tồn tại đúng trạng thái bảo vệ.
- **FR-004**: Khi quy trình đồng bộ phát hiện quyền cũ trong cơ sở dữ liệu không còn nằm trong Danh mục Quyền của mã nguồn, hệ thống PHẢI xóa hẳn quyền đó khỏi cơ sở dữ liệu kèm gỡ toàn bộ liên kết của nó khỏi các vai trò để dữ liệu luôn sạch và khớp 100% với mã nguồn.
- **FR-005**: Giao diện quản trị quyền hạn PHẢI chuyển danh mục quyền sang chế độ **chỉ đọc (Read-only)**, loại bỏ hoàn toàn các thao tác tạo mới, chỉnh sửa và xóa quyền từ bên ngoài; đồng thời cho phép truy vấn danh sách quyền có phân nhóm theo phân hệ.
- **FR-006**: Hệ thống PHẢI hỗ trợ đầy đủ thao tác tạo, xem, cập nhật thông tin, cập nhật danh sách quyền được gán và xóa đối với các vai trò tùy chỉnh trong cơ sở dữ liệu.
- **FR-007**: Mỗi vai trò PHẢI có thuộc tính `is_system` (mặc định `false`) và `is_superuser` (mặc định `false`). Hệ thống PHẢI chặn xóa và chặn đổi mã định danh đối với các vai trò có `is_system = true`, và PHẢI chặn thao tác tự tạo hoặc tự bật `is_superuser = true` qua các điểm cuối quản trị vai trò thông thường.
- **FR-008**: Hệ thống PHẢI loại bỏ hoàn toàn mọi câu lệnh kiểm tra cứng theo tên vai trò (như kiểm tra tên `"admin"`, `"superadmin"`, `"hr"`, `"leader"`, `"manager"`) trên toàn bộ logic nghiệp vụ; mọi kiểm tra quyền chỉ được đánh giá dựa trên cờ `is_superuser` và tập mã quyền mà chủ thể đang nắm giữ.
- **FR-009**: Hệ thống PHẢI cung cấp cơ chế kiểm tra quyền sở hữu tài nguyên dùng chung (cho phép chủ sở hữu tài nguyên HOẶC người có quyền quản lý/xem toàn bộ tương ứng) và chính sách phân quyền tập trung cho các phân hệ có quy tắc đặc thù (như người tạo buổi sinh hoạt), thay thế toàn bộ các hàm kiểm tra quyền cục bộ lặp đi lặp lại ở các phân hệ.
- **FR-010**: Hệ thống PHẢI giữ nguyên cơ chế bảo vệ chống xóa vai trò tùy chỉnh khi vai trò đó đang được gán cho người dùng hoặc khóa API (trả về lỗi nghiệp vụ rõ ràng để quản trị viên gỡ gán trước).
- **FR-011**: Quá trình nâng cấp dữ liệu hiện có PHẢI bảo toàn quyền hoạt động của các tài khoản quản trị và thành viên hiện hành (gắn cờ `is_system`/`is_superuser` cho vai trò nền tảng và ánh xạ quyền hiện có sang danh mục mới).
- **FR-012**: Hệ thống PHẢI cung cấp thao tác cập nhật trọn bộ danh sách quyền hạn cho một vai trò và đồng bộ giao diện Quản lý Vai trò trên Web Frontend tương ứng (hiển thị trạng thái vai trò hệ thống/toàn quyền, khóa nút xóa/sửa mã đối với vai trò `is_system = true`, hiển thị danh sách quyền nhóm theo phân hệ để tick chọn gán cho vai trò, và đồng bộ lại kiểu dữ liệu API tự động).

### Các Thực thể Chính

- **Quyền hạn (Permission)**: Đại diện cho một năng lực thao tác cụ thể trong hệ thống (mã định danh duy nhất, phân hệ, hành động, mô tả). Được định nghĩa cố định trong mã nguồn và đồng bộ một chiều vào cơ sở dữ liệu.
- **Vai trò (Role)**: Tập hợp các quyền hạn có thể gán cho người dùng hoặc khóa API. Bao gồm mã/tên vai trò, mô tả, cờ bảo vệ vòng đời (`is_system`), cờ toàn quyền (`is_superuser`), và danh sách quyền hạn được gán.
- **Chủ thể Đã xác thực (Authenticated Principal)**: Đại diện bất biến cho người dùng hoặc khóa API trong ngữ cảnh một yêu cầu, mang theo định danh chủ thể, cờ `is_superuser`, và tập hợp đầy đủ các mã quyền được tổng hợp từ các vai trò của chủ thể đó.

## Tiêu chí Thành công *(bắt buộc)*

### Kết quả Đo lường được

- **SC-001**: 100% logic kiểm tra phân quyền trên toàn bộ các phân hệ nghiệp vụ không còn bất kỳ kiểm tra cứng theo tên vai trò nào (`0` lần kiểm tra tên vai trò trong các quy trình nghiệp vụ).
- **SC-002**: 100% các hàm kiểm tra quản trị trùng lặp rải rác ở các phân hệ được hợp nhất về cơ chế kiểm tra quyền/chính sách tập trung (giảm từ gần 10 bản sao rải rác xuống còn 1 cơ chế dùng chung và các chính sách chuyên biệt theo phân hệ khi cần).
- **SC-003**: Quản trị viên có thể tạo một vai trò mới với tên bất kỳ, gán tập quyền mong muốn và áp dụng cho thành viên có hiệu lực ngay trong vòng dưới 1 phút mà không cần sửa mã nguồn hay khởi động lại dịch vụ.
- **SC-004**: Chạy quy trình đồng bộ danh mục quyền liên tiếp nhiều lần trên cùng cơ sở dữ liệu cho kết quả đồng nhất 100%, không phát sinh lỗi và hoàn thành trong dưới 5 giây khi khởi động container.
- **SC-005**: 100% các thao tác xóa/sửa mã vai trò hệ thống (`is_system = true`) hoặc leo thang `is_superuser = true` qua giao diện quản trị đều bị chặn thành công.

## Giả định

- Hệ thống tiếp tục sử dụng cơ chế xác thực hiện tại (JWT cho người dùng và API Key cho hệ thống ngoài), không thay đổi giao thức đăng nhập.
- Việc phân quyền chi tiết theo cấu trúc Đội nhóm (Team Leader chỉ quản lý thành viên trong cùng Team) chưa nằm trong phạm vi đợt chuẩn hóa RBAC này trừ khi có yêu cầu mở rộng riêng; các quyền hiện tại tập trung vào phạm vi cá nhân (`own`) và toàn hệ thống (`all` / `manage`).
- Zalo Mini App không chứa màn hình quản trị vai trò/phân quyền nên không bị ảnh hưởng bởi việc chuyển danh mục quyền sang chỉ đọc.
