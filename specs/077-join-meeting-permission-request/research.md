# Nghiên cứu kỹ thuật: Đơn Xin Phép Tham Gia Buổi Sinh Hoạt (`JOIN_MEETING`)

**Feature**: `077-join-meeting-permission-request` | **Date**: 2026-12-16

Tài liệu này tổng hợp các quyết định kỹ thuật rút ra từ khảo sát thực tế mã nguồn `backend/` và `frontend/` để đảm bảo tuân thủ 100% Hiến pháp dự án (`constitution.md` v1.14.0).

---

## 1. Kiến trúc Domain & Strategy Pattern cho loại đơn mới

- **Decision**: Thêm giá trị `JOIN_MEETING = "JOIN_MEETING"` vào `RequestCategory(StrEnum)`, thêm Value Object bất biến `JoinMeetingPayload(BasePermissionPayload)` vào `PermissionPayloadUnion`, và triển khai `JoinMeetingStrategy(PermissionStrategy[JoinMeetingPayload])` đăng ký vào `PermissionStrategyRegistry` thông qua Dishka `PermissionRequestModuleProvider`.
- **Rationale**:
  - Domain `permission_request` đã chuẩn hóa hoàn toàn theo Strategy Pattern (`AbsenceStrategy`, `LateStrategy`, `PostponeStrategy`, `ChangeMeetingStrategy`, `OtherStrategy`) và Pydantic Discriminated Union (`Field(discriminator="category")`), tuân thủ Nguyên tắc I, IX, XIII, XVII.
  - `PermissionRequest.meeting_id` property chỉ cần bổ sung nhánh `JoinMeetingPayload(meeting_id=mid)` trong `match self.payload:` để toàn bộ đọc/hiển thị chi tiết (`GetPermissionRequestDetailUseCase`) tự động nạp `meeting: MeetingResponse` mà không cần viết thêm logic rẽ nhánh.
- **Alternatives considered**:
  - Mở lại tùy chọn `old_meeting_id: int | None` trên `CHANGE_MEETING`: **Loại bỏ** vì đi ngược lại quyết định của spec `058-require-current-meeting-for-change` (đổi ca bắt buộc phải đang có mặt ở ca cũ) và yêu cầu của người dùng là tạo 1 loại đơn riêng biệt.

---

## 2. Cơ sở dữ liệu & Alembic Migration

- **Decision**: **Không cần tạo Alembic migration mới**.
- **Rationale**:
  - Trong `backend/app/permission_request/infrastructure/model.py`, cột `category` có kiểu `String(100)` (không phải PostgreSQL native `ENUM`) và cột `payload` có kiểu `PydanticPayloadType` (`JSON`).
  - Index chức năng `ix_permission_requests_payload_meeting_id` trên `((payload ->> 'meeting_id'::text)::integer)` đã tồn tại sẵn, tự động phục vụ truy vấn theo `meeting_id` cho `JOIN_MEETING`.
  - Lưu ý quan trọng trong `_normalize_payload_dict`: vì `JoinMeetingPayload` luôn lưu trường `"category": "JOIN_MEETING"` trong JSON khi đi qua `PydanticPayloadType.process_bind_param`, mọi bản ghi mới đều có discriminator rõ ràng và không bị nhầm với `AbsencePayload` (vốn chỉ dùng nhánh fallback suy diễn cho dữ liệu cũ thiếu key `category`).
- **Alternatives considered**:
  - Tạo bảng riêng cho đơn xin tham gia buổi sinh hoạt: **Loại bỏ** vì vi phạm tính đồng nhất của `permission_requests` và phá vỡ danh sách/bộ lọc/chi tiết đơn dùng chung.

---

## 3. Khóa giao dịch (Concurrency Lock), Quy tắc Sức chứa & Hoàn tác (Rollback)

- **Decision**:
  - **Validate & Auto-Approve (`JoinMeetingStrategy.validate` & `on_created`)**:
    1. Lấy buổi sinh hoạt đích bằng `self.meeting_repo.get_meeting_with_lock(meeting_id)` (SQL `SELECT ... FOR UPDATE`) để khóa hàng trong giao dịch hiện tại, ngăn race condition khi nhiều người xin ghế cuối cùng đồng thời.
    2. Kiểm tra buổi tồn tại (`404` nếu không tìm thấy).
    3. Kiểm tra `current_time < ensure_utc(meeting.start_time)` (`400` nếu đã bắt đầu/kết thúc), tuân thủ Nguyên tắc III (UTC-aware).
    4. Kiểm tra người tạo đơn chưa nằm trong `meeting.participants` (`400` với thông báo *"Bạn đã có mặt trong danh sách tham gia của buổi sinh hoạt này"*).
    5. Tính ghế trống bằng Aggregate Root `meeting.calculate_available_seats(max_seats=settings.MAX_SEATS, absence_user_ids=absence_user_ids)` (SSOT theo Nguyên tắc XIX); nếu `available_seats <= 0` thì raise `400` (*"Buổi sinh hoạt đã hết chỗ ngồi (0/{settings.MAX_SEATS})"*).
    6. Trong `on_created`: thêm bản ghi `MeetingParticipant(user_id=user_id, meeting_id=meeting_id, role=ParticipantRole.TRAINEE, attendance_status=AttendanceStatus.NOT_CHECKED_IN, punctuality_status=PunctualityStatus.PENDING)` bằng `participant_repo.add_participant(...)` (hỗ trợ upsert sạch sẽ vì `remove_participant` là hard-delete). Không xóa/gỡ participant khỏi bất kỳ buổi sinh hoạt nào khác.
  - **Rollback khi xóa đơn (`JoinMeetingStrategy.on_deleted`)**:
    - Đảm bảo nhất quán với `DeletePermissionRequestUseCase` và `ChangeMeetingStrategy.on_deleted`: khi Admin xóa đơn `JOIN_MEETING`, chỉ cho phép hoàn tác nếu buổi sinh hoạt chưa bắt đầu và thành viên chưa điểm danh (`AttendanceStatus.NOT_CHECKED_IN`), khi đó gọi `participant_repo.remove_participant(meeting_id, user_id)`.
    - Khi khôi phục đơn (`RestorePermissionRequestUseCase`), cơ chế có sẵn tự động gọi lại `strategy.validate(entity)` (kiểm tra lại chưa tham gia, chưa bắt đầu, còn ghế) rồi `strategy.on_created(...)`.
- **Rationale**: Tái sử dụng hoàn toàn cơ chế lock + SSOT seat calculation đã chứng minh ổn định trong `ChangeMeetingStrategy`, đảm bảo độ chính xác ghế 100%.
- **Alternatives considered**:
  - Kiểm tra sức chứa không khóa hàng (optimistic check): **Loại bỏ** vì dễ vượt `MAX_SEATS` khi 2 thành viên cùng gửi đơn vào ghế cuối.

---

## 4. Domain Event & Thông báo đa kênh (Plain Text)

- **Decision**:
  - Tạo Domain Event riêng `MeetingParticipantJoined(DomainEvent)` (gồm `request_id`, `user_id`, `meeting_id`, `note`) và Handler bất đồng bộ `MeetingParticipantJoinedNotificationHandler(EventHandler[MeetingParticipantJoined])`, đăng ký trong `backend/app/core/events.py` và `PermissionRequestModuleProvider`.
  - Cập nhật `PermissionRequestNotificationHandler` (`PermissionRequestCreated`) thêm nhánh `case RequestCategory.JOIN_MEETING: category_text = "Xin tham gia buổi sinh hoạt"`.
  - Trong `MeetingParticipantJoinedNotificationHandler`:
    1. Gửi thông báo văn bản thuần (Nguyên tắc XI — không raw markdown) cho cá nhân thành viên xác nhận đã tham gia thành công (tên buổi, thời gian theo `user.timezone`, kèm cảnh báo ca trực nhật phòng Lab nếu buổi đó có `active_duties` tương tự `MeetingParticipantTransferredNotificationHandler`).
    2. Gửi thông báo văn bản thuần vào `settings.DISCORD_PERMISSION_ROOM_ID` báo biến động sĩ số (+1 thành viên tham gia vào buổi sinh hoạt).
- **Rationale**: Tách biệt rõ ngữ nghĩa sự kiện giữa "đổi ca" (`MeetingParticipantTransferred`) và "tham gia mới" (`MeetingParticipantJoined`), tuân thủ Nguyên tắc IV (Event-Driven Decoupling) và Nguyên tắc XI (Plain Text Notifications).
- **Alternatives considered**:
  - Tái sử dụng `MeetingParticipantTransferred` với `old_meeting_id=None`: **Loại bỏ** vì tiêu đề và nội dung thông báo của `MeetingParticipantTransferred` là "ĐỔI CA SINH HOẠT" / "Rút khỏi: ...", dễ gây hiểu nhầm cho học viên và ban quản trị.

---

## 5. Lọc danh sách buổi sinh hoạt chưa tham gia trên Web Frontend

- **Decision**:
  - Bổ sung trường non-null `is_participating: bool = False` vào `MeetingSeatAvailabilityDto` (trong `backend/app/meeting/schemas/meeting_schemas.py`), truyền `user_id: int | None` (từ `CurrentUser.id` tại controller `/meetings/upcoming-with-seats`) vào `GetUpcomingMeetingsWithSeatsUseCase.execute(...)` để tính chính xác `is_participating = any(p.user_id == user_id for p in m.participants)`.
  - Chạy `npm run generate:api` trên `frontend/` để đồng bộ tự động OpenAPI types (`RequestCategory` thêm `"JOIN_MEETING"` và `MeetingSeatAvailabilityDto` thêm `is_participating: boolean`), tuân thủ Nguyên tắc XVI.
  - Trên Web Frontend:
    - Cập nhật `constants.ts` (`CATEGORY_COLORS.join_meeting = 'cyan'`, `CATEGORY_LABELS.join_meeting = 'Xin tham gia buổi sinh hoạt'`).
    - Cập nhật `PermissionFormModal.tsx` (trang quản trị) và `PermissionRequestModal.tsx` (trang cá nhân / user): thêm tùy chọn `JOIN_MEETING`, hiển thị dropdown chọn buổi sinh hoạt lọc từ `eligibleUpcomingMeetings.filter((m) => !m.is_participating)` kèm thẻ trạng thái ghế (`Còn X/Y chỗ` / `Hết chỗ`, disable khi `m.is_full`), ẩn trường `start_time` và `old_meeting_id`.
    - Cập nhật `PermissionFilterBar.tsx`: thêm `<Option value="JOIN_MEETING">Xin tham gia buổi sinh hoạt</Option>` ở cả bộ lọc desktop và mobile.
    - Cập nhật `PermissionDetailDrawer.tsx` và `TrashPermissionRequestPage.tsx`: hiển thị thẻ thông tin buổi sinh hoạt đích cho đơn `JOIN_MEETING` (Drawer đã tự hiển thị `item.meeting` ở nhánh `else` nhưng cần cập nhật label/giờ hiển thị rõ `DD/MM/YYYY HH:mm`, và `TrashPermissionRequestPage` bổ sung `rec.category === 'JOIN_MEETING'`).
- **Rationale**:
  - Tuân thủ Nguyên tắc V (Non-Null Contract DTOs, tương thích ngược API), Nguyên tắc VIII (Frontend Component Modularity), Nguyên tắc XII (Server-driven filtering trên bảng đơn), Nguyên tắc XVI (OpenAPI SSOT type generation).
- **Alternatives considered**:
  - Gọi thêm API lấy danh sách meeting của user rồi tự trừ trên Frontend: **Loại bỏ** vì phát sinh thêm round-trip HTTP và dễ lệch dữ liệu khi danh sách phân trang.
