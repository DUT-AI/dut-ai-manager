# Feature Specification: Thiết kế lại Hệ thống Quản lý, Nộp & Theo dõi Bài tập (Quiz ↔ Manage)

**Feature Branch**: `087-homework-system-redesign`

**Created**: 2026-12-20

**Status**: Clarified & Ready for Planning

**Input**: Thiết kế lại toàn diện luồng tạo bài tập, chọn bài con, nộp/đồng bộ bài từ Quiz sang Manage, quy tắc chấm đạt SSOT trên Manage, Admin Tracking ma trận 1 bảng và Báo cáo chưa nộp (bỏ hẳn default `is_passed=True` vì Quiz không gửi trường `is_passed`).

## Clarifications

### Session 2026-12-20
- Q: Giữa hai hệ thống Quiz và Manage, ranh giới trách nhiệm (SSOT) cho việc tạo bài tập, chấm bài và giao bài nên được phân chia như thế nào? → A: Quiz là SSOT nội dung học thuật (Lesson, bài con, câu hỏi Game) & kết quả chấm thô; Manage là SSOT giao bài, hạn nộp, tracking, xét vi phạm và Manage tự quyết định `is_passed` cho từng bài con.
- Q: Tiêu chuẩn để một bài con Coding và một lượt Game được tính là Đạt (`is_passed = true`) trên Manage? → A: Coding đạt khi trạng thái chấm đã hoàn tất và `score >= 7`; Game đạt khi trả lời hết toàn bộ số lượng câu hỏi mà không bị thua cuộc (không hết mạng). Bỏ hẳn trường/default `is_passed=True` vì Quiz đẩy sang Manage không có trường `is_passed`.
- Q: Cơ chế đồng bộ kết quả nộp bài từ Quiz sang Manage? → A: 3 lớp (Webhook realtime + Worker tự đối soát định kỳ & trước khi quét quá hạn + Đồng bộ thủ công luôn mở).
- Q: Cách tạo bài tập & xử lý thay đổi danh mục bài con từ Quiz sau khi đã giao? → A: Form tạo/sửa bài cho tìm kiếm & chọn Lesson trực tiếp từ Quiz, sau đó chọn đích danh các bài con Coding bắt buộc (ví dụ chọn 3/5 bài). Khi đồng bộ: xóa mềm `is_active = false` nếu Quiz gỡ bài con (giữ lịch sử nộp), giữ nguyên dữ liệu cũ nếu Quiz lỗi mạng, và không tự ghi đè `requires_coding` / `requires_game`.
- Q: Bố cục Admin Tracking, Báo cáo và quản lý Deadline? → A: 1 bảng ma trận học viên tổng hợp + Drawer/Modal lịch sử tính theo hạn cá nhân; Báo cáo tách riêng nhóm *Chưa được giao bài*; tách rõ 2 deadline: **deadline chung** (`homeworks.deadline`, khởi tạo lúc ban đầu) và **deadline cá nhân của user** (`homework_assignees.deadline`, có thể đã gia hạn/delay).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tạo & Sửa bài tập từ Lesson trên Quiz với bài con chỉ định và 2 mức Deadline (Priority: P1)

Admin mở form tạo hoặc sửa bài tập trên Manage, tìm kiếm và chọn Lesson trực tiếp từ Quiz. Hệ thống hiển thị thông tin phần Coding/Game của Lesson cùng danh sách bài tập con Coding để admin tick chọn đích danh những bài bắt buộc (ví dụ 3/5 bài), thiết lập **hạn nộp chung** (`homeworks.deadline`) và giao cho thành viên/team.

**Why this priority**: Ngăn lỗi tạo bài tập rỗng danh mục bài con ngay từ gốc và giải quyết nhu cầu giao một tập con bài tập thực tế.

**Independent Test**: Tạo bài tập bằng cách tìm Lesson từ Quiz, chỉ chọn 3/5 bài con và đặt hạn nộp chung; kiểm tra DB lưu đủ `homeworks.deadline`, `homework_exercises` (3 bài `is_active=True`), `homework_assignees.deadline` khởi tạo bằng hạn chung, và từ chối tạo (fail-fast) nếu bật Coding mà không có bài con hợp lệ.

**Acceptance Scenarios**:

1. **Given** Quiz có Lesson `ml-week-1` gồm 5 bài Coding và có Game, **When** admin tìm kiếm Lesson, chọn 3 bài con cụ thể, bật cả Coding và Game, đặt hạn nộp chung `25/12/2026 23:59` và giao cho 10 thành viên, **Then** Manage lưu `homeworks.deadline`, 3 dòng `homework_exercises` (`is_active=True`), 10 dòng `homework_assignees` với `deadline` bằng hạn chung.
2. **Given** admin bật `requires_coding=True` nhưng Quiz API trả lỗi/timeout hoặc admin chưa chọn bài con nào, **When** bấm lưu, **Then** hệ thống trả `ValidationDomainError` và không tạo bài tập rỗng.
3. **Given** 1 học viên đã được gia hạn `homework_assignees.deadline` thêm 3 ngày, **When** admin cập nhật `homeworks.deadline` mà không bật `force_override_deadlines`, **Then** hạn nộp chung và hạn của các học viên chưa gia hạn được cập nhật, còn hạn cá nhân của học viên đã gia hạn vẫn được giữ nguyên.

### User Story 2 - Manage tự tính `is_passed` từ dữ liệu chấm thô & Đồng bộ 3 lớp (Priority: P1)

Khi học viên nộp bài Coding hoặc hoàn thành lượt Game bên Quiz, Quiz gửi dữ liệu chấm thô (**không có trường `is_passed`**) qua Webhook hoặc API đồng bộ. Manage tự tính `is_passed` theo quy tắc nghiệp vụ duy nhất (SSOT), đồng thời Worker tự động đối soát trước giờ quét vi phạm quá hạn và nút Đồng bộ thủ công luôn khả dụng.

**Why this priority**: Chấm dứt triệt để tình trạng bài chưa đạt (`score < 7`, đang chấm dở, hoặc thua Game do hết mạng) nhưng vẫn hiển thị là đã hoàn thành, đồng thời ngăn phạt oan khi webhook rớt gói tin.

**Independent Test**: Gửi các payload Coding (`status=PENDING`, `status=GRADED & score=6.5`, `status=GRADED & score=7.0`) và Game (`is_game_over=True`, `answered_count < total_questions`, `is_completed=True & is_game_over=False & answered_count == total_questions`) không chứa `is_passed`; xác minh chỉ các lượt đạt đúng chuẩn mới có `is_passed=True`.

**Acceptance Scenarios**:

1. **Given** Quiz đẩy webhook Coding với `grading_status="GRADED"`, `score=6.5` (không có `is_passed`), **When** Manage xử lý, **Then** submission được lưu với `is_passed=False` và bài con tương ứng hiển thị **Chưa đạt**.
2. **Given** Quiz đẩy webhook Coding với `grading_status="PENDING"`, `score=None`, **When** Manage xử lý, **Then** submission được lưu với `is_passed=False`. Khi lần sync/webhook sau cập nhật `grading_status="GRADED"`, `score=8.0` cùng `external_submission_id`, submission được cập nhật idempotent thành `is_passed=True`.
3. **Given** Quiz đẩy Game session có `is_completed=True`, `answered_count=10`, `total_questions=10`, `is_game_over=True` (thua/hết mạng), **When** Manage xử lý, **Then** submission được lưu với `is_passed=False`.
4. **Given** một bài tập đến ngày chốt vi phạm quá hạn, **When** Leader Worker chạy job quét quá hạn, **Then** Worker tự động chạy bước đối soát đồng bộ từ Quiz trước khi đánh giá và phát sự kiện `HomeworkOverdueDetectedEvent`.

### User Story 3 - Admin Tracking 1 bảng ma trận, Báo cáo chính xác & Khóa RBAC (Priority: P2)

Admin xem chi tiết tiến độ 1 bài tập trên **1 bảng ma trận học viên duy nhất** (hiển thị Trạng thái tổng, Coding `x/y`, Game, Hạn nộp cá nhân kèm nhãn *Đã gia hạn* nếu khác hạn chung, Thời điểm hoàn thành) và mở Drawer/Modal xem lịch sử từng lần nộp chấm đúng/trễ theo **hạn cá nhân**. Tab Báo cáo tách riêng thành viên *Chưa được giao bài* khỏi *Hoàn thành tất cả*.

**Why this priority**: Giúp admin rà soát tiến độ 100% chính xác trên một màn hình, sửa sai lệch hiển thị timeline và vá toàn bộ lỗ hổng phân quyền trên API bài tập.

**Independent Test**: Mở trang chi tiết bài tập yêu cầu cả Coding & Game có học viên làm dở 2/3 bài, học viên được gia hạn và học viên chưa nộp; kiểm tra bảng ma trận, modal lịch sử dùng deadline cá nhân, tab Báo cáo tách nhóm chưa giao bài, và học viên thường bị chặn `403` khi gọi endpoint quản trị.

**Acceptance Scenarios**:

1. **Given** bài tập yêu cầu 3 bài Coding và Game, học viên A đã đạt 2/3 Coding và đạt Game, **When** admin xem bảng ma trận, **Then** học viên A hiện trạng thái **Đang làm dở**, cột Coding `2/3 bài`, cột Game `Đạt` (không bị gộp nhãn mâu thuẫn "Chưa nộp bài").
2. **Given** học viên B có hạn cá nhân được gia hạn muộn hơn hạn chung 2 ngày và nộp đạt sau hạn chung nhưng trước hạn cá nhân, **When** admin mở lịch sử nộp bài của B, **Then** dòng học viên gắn tag **Đã gia hạn**, và mọi lần nộp trong modal chấm **Đúng hạn** theo hạn cá nhân của B.
3. **Given** thành viên C đang active nhưng chưa được giao bài tập nào, **When** admin mở tab Báo cáo, **Then** C hiển thị trạng thái **Chưa được giao bài** thay vì **Hoàn thành tất cả**.
4. **Given** người dùng chỉ có `HomeworkPermission.READ` (không có `MANAGE`), **When** gọi `GET /homeworks/{id}/submission-status`, `GET /homeworks/report/unsubmitted`, hoặc `GET /homeworks/{id}/users/{other_uid}/submissions`, **Then** hệ thống trả HTTP `403 Forbidden`.

### User Story 4 - My Homework chính xác & Đồng bộ thủ công luôn mở (Priority: P2)

Học viên xem danh sách và chi tiết bài tập của mình trên My Homework với trạng thái đồng nhất 100% từ SSOT backend, thấy rõ điểm và trạng thái từng bài con đã được chỉ định, và có thể bấm **Đồng bộ từ Quiz** kể cả khi bài tập đang hiển thị Đã hoàn thành.

**Why this priority**: Đảm bảo học viên luôn tự kiểm tra và cập nhật được kết quả mới nhất mà không bị mắc kẹt bởi trạng thái cache/false-positive cũ.

**Independent Test**: Mở `MyHomeworkPage` và `MyHomeworkDetailPage` cho bài tập đã hoàn thành và chưa hoàn thành; xác minh nút **Đồng bộ từ Quiz** luôn hiển thị, banner timeline không báo đỏ khi nộp lại sau deadline sau khi đã đạt đúng hạn.

**Acceptance Scenarios**:

1. **Given** học viên đã hoàn thành đúng hạn bài tập, sau deadline nộp thêm lần cải thiện điểm, **When** mở `MyHomeworkDetailPage`, **Then** trạng thái bài tập và banner timeline vẫn giữ **Đã hoàn thành • Đúng hạn** theo mốc `first_passed_at`.
2. **Given** bài tập đang ở trạng thái **Đã hoàn thành**, **When** học viên xem card hoặc trang chi tiết, **Then** nút **Đồng bộ từ Quiz** vẫn hiển thị và hoạt động bình thường.

### Edge Cases

- Bài tập cũ trong DB có `requires_coding=True` nhưng `homework_exercises` bị rỗng: không fallback `1/1`, trả `NOT_STARTED` (`0/0 bài`) và cảnh báo cần đồng bộ/chỉ định bài con.
- Quiz gỡ bỏ một bài con đã được admin chỉ định: sync đánh dấu `is_active=False` trên `homework_exercises` (xóa mềm), không xóa các bản ghi `homework_submissions` lịch sử.
- Quiz thêm bài con mới vào Lesson sau khi admin đã chọn đích danh 3/5 bài (`selection_mode="SELECTED"`): sync không tự động thêm bài mới vào danh sách bắt buộc; nếu `selection_mode="ALL"` thì tự động thêm.
- Quiz API lỗi mạng/timeout trong lúc sync: giữ nguyên danh mục bài con và các lượt nộp hiện có, không xóa trắng và không ghi đè `requires_coding`/`requires_game`.
- Payload Coding không có `grading_status` hoặc `score=None`: đánh `is_passed=False`.
- Payload Game thiếu `total_questions` (`<= 0`) hoặc `is_game_over` không xác định: đánh `is_passed=False` (fail-closed, tuyệt đối không default `True`).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST cung cấp API proxy `GET /api/v1/homeworks/quiz/lessons` (và lấy metadata + exercises theo slug) để admin tìm kiếm Lesson và chọn đích danh các bài con Coding (`selected_exercise_ids`) trên form tạo/sửa bài tập.
- **FR-002**: Khi tạo bài tập với `requires_coding=True`, hệ thống MUST kiểm tra fail-fast (từ chối nếu không lấy được danh mục bài con từ Quiz hoặc danh sách bài con được chọn rỗng).
- **FR-003**: Hệ thống MUST lưu tách biệt 2 deadline: **hạn nộp chung** (`homeworks.deadline`, khởi tạo ban đầu) và **hạn nộp cá nhân** (`homework_assignees.deadline`, hỗ trợ gia hạn riêng).
- **FR-004**: Hệ thống MUST bỏ hoàn toàn trường `is_passed` khỏi input webhook/sync từ Quiz và bỏ mọi giá trị mặc định `is_passed=True` (DB `server_default="false"`, DTO và frontend `submissionUtils.ts` không fallback `true`).
- **FR-005**: Manage MUST tự tính `is_passed` tại Domain Policy SSOT:
  - Coding: `grading_status` đã hoàn tất (`GRADED`/`COMPLETED`/`EVALUATED`/`PASSED`/`ACCEPTED`) **VÀ** `score >= 7.0`.
  - Game: `is_completed == True` **VÀ** `total_questions > 0` **VÀ** `answered_count >= total_questions` **VÀ** `is_game_over == False` (và `remaining_lives > 0` nếu có).
- **FR-006**: Hệ thống MUST loại bỏ nhánh fallback `1/1` trong `evaluate_coding_part` khi `active_exercises` rỗng.
- **FR-007**: Luồng Sync MUST không tự ghi đè `requires_coding`/`requires_game`, phải xóa mềm (`is_active=False`) bài con bị Quiz gỡ bỏ, tôn trọng `selection_mode` (`SELECTED` vs `ALL`), và giữ nguyên dữ liệu cũ khi Quiz API lỗi.
- **FR-008**: Hệ thống MUST triển khai đồng bộ 3 lớp: (1) Webhook realtime idempotent, (2) Worker cron đối soát định kỳ + đối soát bắt buộc ngay trước `CheckOverdueHomeworkCommandHandler`, (3) Đồng bộ thủ công luôn mở cho Admin và Học viên.
- **FR-009**: Màn hình Admin Tracking (`HomeworkDetailPage`) MUST hiển thị 1 bảng ma trận học viên tổng hợp (Trạng thái tổng, Coding `x/y`, Game, Hạn cá nhân + cờ *Đã gia hạn*, Thời điểm hoàn thành) và Drawer/Modal lịch sử chấm đúng/trễ theo **hạn cá nhân**.
- **FR-010**: Báo cáo chưa nộp (`HomeworkReportTab` & `GetUnsubmittedHomeworkReportQueryHandler`) MUST trả thêm `assigned_count`, tách rõ nhóm *Chưa được giao bài* khỏi *Hoàn thành tất cả*, và loại bỏ N+1 query.
- **FR-011**: Controller `app/homework/controller.py` MUST khóa chặt RBAC: bỏ endpoint `POST /homeworks/{homework_id}/submissions` cho user thường, xóa route alias lỗi `GET /users/{user_id}/submissions`, và yêu cầu `HomeworkPermission.MANAGE` (hoặc ownership `current_user.user_id == user_id`) cho mọi endpoint quản trị/cross-user.

### Key Entities

- **Homework**: Đại diện bài tập được giao trên Manage; sở hữu `title`, `slug`, `link`, `deadline` (hạn nộp chung), `requires_coding`, `requires_game`, `selection_mode` (`SELECTED` | `ALL`), `last_synced_at`.
- **HomeworkExercise**: Bài tập con Coding được chỉ định thuộc một `Homework`; sở hữu `exercise_id`, `title`, `order_index`, `is_active` (xóa mềm).
- **HomeworkAssignee**: Phân công 1 học viên làm 1 `Homework`; sở hữu `deadline` (hạn nộp cá nhân, độc lập với `homeworks.deadline` khi có gia hạn).
- **HomeworkSubmission**: Bản ghi append-only từng lần nộp Coding hoặc lượt chơi Game; lưu dữ liệu chấm thô trong `details` (`CodingSubmissionDetails` / `GameSubmissionDetails`) và kết quả `is_passed` do Manage tính (mặc định `False`).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 0% trường hợp bài nộp Coding `score < 7` / chưa chấm xong hoặc Game thua cuộc (hết mạng / chưa trả lời hết câu) bị đánh dấu `is_passed=True` trong toàn bộ unit & integration tests.
- **SC-002**: 0% trường hợp bài tập thiếu danh mục bài con bị chấm nhầm hoàn thành `1/1`.
- **SC-003**: Báo cáo chưa nộp (`GET /api/v1/homeworks/report/unsubmitted`) thực thi tối đa <= 5 truy vấn SQL bất kể số lượng thành viên active (loại bỏ hoàn toàn N+1).
- **SC-004**: 100% endpoint quản trị & cross-user trên `/api/v1/homeworks` trả `403 Forbidden` khi gọi bằng tài khoản chỉ có `HomeworkPermission.READ`.
- **SC-005**: Admin xác định được đầy đủ trạng thái Coding, Game, hạn chung vs hạn cá nhân của từng học viên trên cùng 1 màn hình ma trận không cần chuyển tab.
