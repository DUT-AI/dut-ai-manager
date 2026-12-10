# API Contracts: Meeting Attendance, Check-in/Check-out & Meeting Permission Requests

**Feature**: `076-meeting-attendance-refactor`  
**Base Prefix**: `/api/v1`  
**Envelope**: `ApiResponse[T]` (chuẩn hệ thống)

> **Single Source of Truth (Constitution XVI)**: Backend Pydantic schemas sinh OpenAPI JSON tại `/api/v1/openapi.json`; Frontend chạy `npm run generate:api` để đồng bộ kiểu TypeScript tự động, không định nghĩa lại thủ công.

---

## 1. Read DTOs — Meeting & Participant

### `ParticipantResponse`
```json
{
  "id": 101,
  "user_id": 12,
  "role": "TRAINEE",
  "user_name": "Nguyễn Văn A",
  "user_avatar_url": "https://...",
  "attendance_status": "CHECKED_IN",
  "punctuality_status": "LATE_EXCUSED",
  "check_in_method": "CARD",
  "is_manual_override": false,
  "check_in_at": "2026-12-10T07:15:00+00:00",
  "check_out_at": null,
  "link_image": null,
  "pending_permission_category": "LATE",
  "expected_arrival_time": "2026-12-10T07:20:00+00:00"
}
```

- `attendance_status`: `"NOT_CHECKED_IN" | "CHECKED_IN" | "CHECKED_OUT" | "ABSENT"` (non-null)
- `punctuality_status`: `"PENDING" | "ON_TIME" | "LATE_EXCUSED" | "LATE_UNEXCUSED" | "ABSENT_EXCUSED" | "ABSENT_UNEXCUSED"` (non-null)
- `check_in_method`: `"ADMIN" | "CARD" | "FACE" | null`
- `is_manual_override`: `boolean`
- `pending_permission_category`: `"ABSENCE" | "LATE" | null` (nạp từ đơn phép còn hiệu lực của participant cho buổi họp đó khi trả về `MeetingDetailResponse`)
- `expected_arrival_time`: ISO 8601 UTC string hoặc `null` (chỉ có khi `pending_permission_category == "LATE"`)

---

## 2. Check-in / Check-out Endpoints

### 2.1 `POST /api/v1/meetings/check-in` (Face / Image Check-in)
- **Auth**: Yêu cầu `hasPermission(MeetingPermission.CHECK_IN)` (khôi phục kiểm soát quyền).
- **Request**: `multipart/form-data`
  - `user_ids: list[int]` (bắt buộc)
  - `image: UploadFile` (bắt buộc)
  - `occurred_at` / `client_time` (tùy chọn, ISO 8601)
  - `client_event_id` / `event_id` / `idempotency_key` (tùy chọn)
- **Behavior**:
  - Tìm buổi họp hợp lệ trong cửa sổ `[start_time - 30m, end_time]` (từ chối nếu đã qua `end_time`).
  - Đối chiếu đơn `LATE` còn hiệu lực nếu trễ quá 5 phút.
  - Ghi nhận `attendance_status = CHECKED_IN`, `punctuality_status ∈ {ON_TIME, LATE_EXCUSED, LATE_UNEXCUSED}`, `check_in_method = FACE`, `check_in_event_id`.
  - Lũy đẳng theo `check_in_event_id` và trạng thái đã check-in (`CHECKED_IN` / `CHECKED_OUT`): không ghi đè `check_in_at` hay `check_in_method`, không bắn lại sự kiện thông báo.
- **Response**: `ApiResponse[list[ParticipantResponse]]`

### 2.2 `POST /api/v1/meetings/check-in-with-card` (Card Check-in)
- **Auth**: Yêu cầu `hasPermission(MeetingPermission.CHECK_IN)`.
- **Request**: JSON `{ "card_code": "string" }`
- **Behavior**:
  - Tìm buổi họp ưu tiên (đang diễn ra trước, sau đó sắp bắt đầu gần nhất) trong cửa sổ `[start_time - 30m, end_time]`.
  - Nếu `attendance_status in (CHECKED_IN, CHECKED_OUT)`: trả về thông báo/audio `"bạn đã điểm danh cho buổi họp rồi"` mà không lưu đè hay bắn sự kiện mới (khắc phục lỗi quên `LATE_EXCUSED`).
  - Đối chiếu đơn `LATE` còn hiệu lực, ghi `check_in_method = CARD`, lưu và bắn `ParticipantCheckedIn`.
- **Response**: `audio/wav` kèm header `X-Message`.

### 2.3 `POST /api/v1/meetings/check-out`
- **Auth**: Yêu cầu `hasPermission(MeetingPermission.CHECK_IN)` (khôi phục kiểm soát quyền).
- **Request**: JSON `CheckOutRequest` (`user_id`, thời gian check-out tùy chọn, `client_event_id` / `event_id` / `idempotency_key`).
- **Behavior**:
  - Tìm buổi họp theo cửa sổ tính quanh `check_out_dt` (hỗ trợ offline sync).
  - Kiểm tra lũy đẳng theo `check_out_event_id` (tách biệt hoàn toàn với `check_in_event_id`).
  - Chỉ cho phép check-out khi `attendance_status == CHECKED_IN` và `check_out_dt >= check_in_at`.
  - Chuyển `attendance_status = CHECKED_OUT`, lưu `check_out_at` & `check_out_event_id`, **giữ nguyên** `punctuality_status` và `check_in_method`.
- **Response**: `ApiResponse[list[ParticipantResponse]]`

---

## 3. Admin / Trainer Attendance Management Endpoints

### 3.1 `PUT /api/v1/meetings/{meeting_id}/participants/{user_id}/status`
- **Auth**: `CurrentUser` + `check_meeting_ownership` (Admin hoặc Trainer/Creator buổi họp).
- **Request**: `UpdateParticipantStatusRequest`
```json
{
  "attendance_status": "ABSENT",
  "punctuality_status": "ABSENT_EXCUSED",
  "check_in_at": null,
  "check_out_at": null
}
```
- **Validation**:
  - Xác thực tổ hợp `(attendance_status, punctuality_status)` qua `AttendancePolicy.validate_status_combination` → trả HTTP `400` nếu tổ hợp không hợp lệ.
  - Nếu `attendance_status == NOT_CHECKED_IN` và `punctuality_status == PENDING`: reset `check_in_at = None`, `check_out_at = None`, `link_image = None`, `check_in_method = None`, `is_manual_override = False` (sau đó đánh giá lại nếu user đang có đơn `ABSENCE` còn hiệu lực → `ABSENT_EXCUSED`).
  - Các trường hợp chỉnh tay còn lại: đặt `is_manual_override = True`; nếu chuyển sang `CHECKED_IN`/`CHECKED_OUT` và chưa có `check_in_method` thì gán `check_in_method = ADMIN`; đảm bảo `check_out_at >= check_in_at` nếu cả hai đều có.
- **Response**: `ApiResponse[ParticipantResponse]`

### 3.2 `POST /api/v1/meetings/{meeting_id}/participants/batch-check-in` *(Mới)*
- **Auth**: `CurrentUser` + `check_meeting_ownership` (Admin hoặc Trainer/Creator buổi họp).
- **Request**: `BatchCheckInParticipantsRequest`
```json
{
  "user_ids": [12, 15, 18]
}
```
  - `user_ids`: tùy chọn (`list[int] | None = None`). Nếu truyền danh sách thì chỉ điểm danh các user đó đang ở trạng thái `NOT_CHECKED_IN`; nếu để `null`/rỗng thì tự động điểm danh tất cả thành viên trong buổi họp đang ở `NOT_CHECKED_IN` và không có `punctuality_status == ABSENT_EXCUSED`.
- **Behavior**:
  - Trong 1 transaction duy nhất, cập nhật từng participant hợp lệ sang `attendance_status = CHECKED_IN`, `punctuality_status = ON_TIME`, `check_in_method = ADMIN`, `is_manual_override = True`, `check_in_at = meeting.start_time` (nếu buổi họp đã bắt đầu, hoặc `now` nếu điểm danh trước giờ bắt đầu).
- **Response**: `ApiResponse[list[ParticipantResponse]]`

---

## 4. Permission Request Endpoints (Meeting-Related Rules)

### 4.1 `POST /api/v1/permissions`
- Không thay đổi cấu trúc request `PermissionRequestCreate`, siết chặt quy tắc thẩm định cho `ABSENCE`, `LATE`, `CHANGE_MEETING`:
  - `400`: Đã tới hoặc quá `start_time` của buổi họp (hoặc của buổi nguồn / buổi đích đối với `CHANGE_MEETING`).
  - `400`: Người dùng không thuộc danh sách tham gia buổi họp liên quan.
  - `400`: Người dùng đã check-in tại buổi họp đó (`attendance_status != NOT_CHECKED_IN`).
  - `400`: Đã tồn tại đơn `ABSENCE` hoặc `LATE` còn hiệu lực cho cùng `(user_id, meeting_id)`.
  - `400`: (`LATE`) `start_time` dự kiến đến không thỏa `meeting.start_time < arrival <= meeting.end_time`.
  - `400`: (`CHANGE_MEETING`) Buổi đích hết chỗ ngồi hoặc trùng buổi nguồn.

### 4.2 `DELETE /api/v1/permissions/{request_id}`
- `ABSENCE` / `LATE`: Xóa mềm đơn và đồng bộ lại `punctuality_status` của participant (giữ nguyên `attendance_status`, `check_in_at`, `check_in_method`).
- `CHANGE_MEETING`: Nếu cả hai buổi đều chưa bắt đầu và user chưa check-in ở buổi mới và buổi cũ còn chỗ → xóa mềm và hoàn tác chuyển participant (giữ nguyên `role`); nếu không thỏa → trả HTTP `400` với thông báo rõ ràng.

### 4.3 `POST /api/v1/permissions/{request_id}/restore`
- Chạy lại toàn bộ bước thẩm định `strategy.validate(entity)` (trước `start_time`, không xung đột đơn, còn ghế trống nếu là `CHANGE_MEETING`) trước khi khôi phục và áp dụng lại side-effect; trả HTTP `400` nếu không còn hợp lệ.
