# Mô hình dữ liệu: Đơn Xin Phép Tham Gia Buổi Sinh Hoạt (`JOIN_MEETING`)

**Feature**: `077-join-meeting-permission-request` | **Date**: 2026-12-16

---

## 1. Value Objects & Enums (`permission_request/domain/`)

### `RequestCategory` (Enum mở rộng)

| Giá trị | Ý nghĩa | Ghi chú |
|---------|---------|---------|
| `ABSENCE` | Xin vắng sinh hoạt | Đã có |
| `POSTPONE` | Xin hoãn bài tập | Đã có |
| `LATE` | Xin đi trễ | Đã có |
| `OTHER` | Khác | Đã có |
| `CHANGE_MEETING` | Xin đổi buổi sinh hoạt | Đã có |
| **`JOIN_MEETING`** | **Xin tham gia buổi sinh hoạt** | **Mới** |

### `JoinMeetingPayload` (Pydantic Frozen Value Object — Mới)

Kế thừa `BasePermissionPayload` (`ConfigDict(frozen=True, from_attributes=True)`), tham gia vào Discriminated Union `PermissionPayloadUnion` (`Field(discriminator="category")`):

| Trường | Kiểu dữ liệu | Bắt buộc | Quy tắc kiểm tra |
|--------|--------------|----------|------------------|
| `category` | `Literal[RequestCategory.JOIN_MEETING]` | Có (mặc định `JOIN_MEETING`) | Discriminator của `PermissionPayloadUnion` |
| `meeting_id` | `int` | Có | ID buổi sinh hoạt đích muốn xin tham gia |

---

## 2. Domain Entities (`permission_request/domain/` & `meeting/domain/`)

### `PermissionRequest[JoinMeetingPayload]`

- **Kế thừa**: `BaseEntity` (`id`, `created_by`, `updated_by`, `created_at`, `updated_at`, `is_deleted`).
- **Thuộc tính**:
  - `note: str` — Lý do xin tham gia (bắt buộc).
  - `payload: JoinMeetingPayload` — Chứa `category="JOIN_MEETING"` và `meeting_id`.
- **Derived Properties**:
  - `category` -> `RequestCategory.JOIN_MEETING`.
  - `meeting_id` -> Cập nhật `match self.payload:` bổ sung `JoinMeetingPayload(meeting_id=mid)` để trả về `mid`.
  - `old_meeting_id` -> `None`.
  - `homework_id` -> `None`.
  - `start_time` -> `None`.

### `MeetingParticipant` (Bản ghi được tạo khi tự động duyệt)

| Trường | Giá trị khởi tạo |
|--------|------------------|
| `user_id` | `request.created_by` (người tạo đơn) |
| `meeting_id` | `request.payload.meeting_id` (buổi sinh hoạt đích) |
| `role` | `ParticipantRole.TRAINEE` |
| `attendance_status` | `AttendanceStatus.NOT_CHECKED_IN` |
| `punctuality_status` | `PunctualityStatus.PENDING` |

---

## 3. Domain Events (`permission_request/domain/events.py`)

### `MeetingParticipantJoined` (Mới)

Phát bởi `JoinMeetingStrategy.on_created(...)` qua `EventBus` ngay sau khi thêm participant thành công:

| Trường | Kiểu dữ liệu | Ý nghĩa |
|--------|--------------|---------|
| `request_id` | `int` | ID đơn `PermissionRequest` vừa tạo |
| `user_id` | `int` | ID thành viên vừa được ghi danh |
| `meeting_id` | `int` | ID buổi sinh hoạt đích |
| `note` | `str` (default `""`) | Lý do xin tham gia |

---

## 4. Read DTO mở rộng (`meeting/schemas/meeting_schemas.py`)

### `MeetingSeatAvailabilityDto`

Bổ sung 1 trường non-null (tương thích ngược):

| Trường | Kiểu dữ liệu | Ý nghĩa |
|--------|--------------|---------|
| `id` | `int` | ID buổi sinh hoạt |
| `title` | `str` | Tiêu đề buổi sinh hoạt |
| `start_time` | `datetime` | Thời gian bắt đầu (UTC) |
| `end_time` | `datetime` | Thời gian kết thúc (UTC) |
| `max_seats` | `int` | Số ghế tối đa (`settings.MAX_SEATS`) |
| `occupied_seats` | `int` | Số ghế đang bị chiếm |
| `available_seats` | `int` | Số ghế trống khả dụng |
| `is_full` | `bool` | `available_seats <= 0` |
| **`is_participating`** | **`bool`** | **`True` nếu người dùng hiện tại đang có mặt trong `meeting.participants`, ngược lại `False`** |

---

## 5. Lưu trữ CSDL (Persistence)

- **Bảng `permission_requests`**: Không thay đổi cấu trúc bảng (không cần migration).
  - `category`: lưu `"JOIN_MEETING"` trong cột `VARCHAR(100)` đã đánh index.
  - `payload`: lưu `{"category": "JOIN_MEETING", "meeting_id": <int>}` trong cột `JSON` đã có expression index `ix_permission_requests_payload_meeting_id`.
- **Bảng `meeting_participants`**: Tận dụng khóa unique `(meeting_id, user_id)` và hàm upsert `ParticipantRepository.add_participant(...)`.

---

## 6. Quy tắc kiểm tra hợp lệ & Vòng đời (Validation & Lifecycle)

1. **Tạo đơn (`CreatePermissionRequestUseCase` -> `JoinMeetingStrategy.validate` & `on_created`)**:
   - `meeting_id` bắt buộc (nếu thiếu -> `400`).
   - Khóa buổi sinh hoạt bằng `get_meeting_with_lock(meeting_id)` (`SELECT ... FOR UPDATE`).
   - Buổi sinh hoạt phải tồn tại (nếu không -> `404`).
   - `now_utc < ensure_utc(meeting.start_time)` (nếu không -> `400`).
   - `user_id` chưa tồn tại trong `meeting.participants` (nếu đã có -> `400`).
   - `available_seats = meeting.calculate_available_seats(max_seats=settings.MAX_SEATS, absence_user_ids=absence_user_ids)` phải `> 0` (nếu `<= 0` -> `400`).
   - Lưu `PermissionRequest`, ghi danh `MeetingParticipant`, phát `MeetingParticipantJoined` và `PermissionRequestCreated`.
2. **Xóa đơn (`DeletePermissionRequestUseCase` -> `JoinMeetingStrategy.on_deleted`)**:
   - Buổi sinh hoạt đích phải tồn tại và chưa bắt đầu (`now_utc < ensure_utc(meeting.start_time)`).
   - Thành viên tại buổi đích chưa điểm danh (`attendance_status == AttendanceStatus.NOT_CHECKED_IN`).
   - Xóa bản ghi `MeetingParticipant` bằng `participant_repo.remove_participant(meeting_id, user_id)` rồi soft-delete đơn.
3. **Khôi phục đơn (`RestorePermissionRequestUseCase`)**:
   - Chạy lại `JoinMeetingStrategy.validate(entity)` (kiểm tra lại chưa tham gia, chưa bắt đầu, còn ghế), khôi phục đơn, rồi chạy lại `JoinMeetingStrategy.on_created(...)`.
