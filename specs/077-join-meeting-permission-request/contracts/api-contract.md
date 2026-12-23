# Hợp đồng API: Đơn Xin Phép Tham Gia Buổi Sinh Hoạt (`JOIN_MEETING`)

**Feature**: `077-join-meeting-permission-request` | **Date**: 2026-12-16

Tất cả endpoint sử dụng envelope chuẩn `ApiResponse[T]` và sinh kiểu TypeScript tự động sang `frontend/src/types/api.generated.d.ts` thông qua `npm run generate:api` (Nguyên tắc XVI).

---

## 1. Tạo đơn xin tham gia buổi sinh hoạt

- **Endpoint**: `POST /api/v1/permissions`
- **Authentication**: Bắt buộc (`CurrentUser`)

### Request Body (`PermissionRequestCreate`)

```json
{
  "category": "JOIN_MEETING",
  "meeting_id": 42,
  "note": "Em muốn tham gia thêm buổi sinh hoạt tuần này để củng cố kiến thức."
}
```

> Lưu ý: `old_meeting_id`, `homework_id`, `start_time` không truyền (hoặc `null`).

### Success Response (`200 OK`)

```json
{
  "is_success": true,
  "message": "Tạo yêu cầu xin phép thành công",
  "data": {
    "id": 105,
    "category": "JOIN_MEETING",
    "note": "Em muốn tham gia thêm buổi sinh hoạt tuần này để củng cố kiến thức.",
    "homework_id": null,
    "meeting_id": 42,
    "old_meeting_id": null,
    "start_time": null,
    "created_at": "2026-12-16T04:20:00Z",
    "updated_at": "2026-12-16T04:20:00Z",
    "creator": {
      "id": 12,
      "name": "Nguyễn Văn A",
      "avatar_url": null
    },
    "updater": null
  }
}
```

### Error Responses

| HTTP Status | Điều kiện | Nội dung `detail` |
|-------------|-----------|-------------------|
| `400 Bad Request` | Thiếu `meeting_id` | `"Vui lòng chọn buổi sinh hoạt muốn tham gia"` |
| `404 Not Found` | Không tìm thấy buổi sinh hoạt | `"Không tìm thấy buổi sinh hoạt đã chọn"` |
| `400 Bad Request` | Buổi sinh hoạt đã bắt đầu hoặc kết thúc | `"Không thể xin tham gia buổi sinh hoạt đã bắt đầu hoặc đã kết thúc"` |
| `400 Bad Request` | Người dùng đã có tên trong buổi sinh hoạt | `"Bạn đã có mặt trong danh sách tham gia của buổi sinh hoạt này"` |
| `400 Bad Request` | Buổi sinh hoạt đã hết chỗ (`available_seats <= 0`) | `"Buổi sinh hoạt đã hết chỗ ngồi (0/{MAX_SEATS})"` |

---

## 2. Lọc danh sách và xem chi tiết đơn

- **Danh sách**: `GET /api/v1/permissions?category=JOIN_MEETING&page=1&page_size=20`
  - Trả về `ApiResponse[list[PermissionRequestResponse]]` kèm `PaginationMeta`.
- **Chi tiết**: `GET /api/v1/permissions/{request_id}`
  - Trả về `ApiResponse[PermissionRequestDetailResponse]` trong đó `meeting` được nạp đầy đủ thông tin `MeetingResponse`, còn `old_meeting` và `homework` là `null`.

---

## 3. Xóa (hoàn tác) và Khôi phục đơn

- **Xóa đơn**: `DELETE /api/v1/permissions/{request_id}`
  - Hoàn tác bằng cách xóa thành viên khỏi `meeting_participants` của buổi sinh hoạt đích nếu buổi chưa bắt đầu và thành viên chưa điểm danh.
  - Trả `400 Bad Request` nếu buổi đã bắt đầu hoặc thành viên đã điểm danh/chốt trạng thái.
- **Khôi phục đơn**: `PUT /api/v1/permissions/{request_id}/restore`
  - Chạy lại toàn bộ bước kiểm tra (chưa tham gia, chưa bắt đầu, còn ghế trống) và ghi danh lại thành viên vào buổi sinh hoạt đích.

---

## 4. Lấy danh sách buổi sinh hoạt sắp tới kèm ghế trống & trạng thái tham gia

- **Endpoint**: `GET /api/v1/meetings/upcoming-with-seats`
- **Authentication**: Bắt buộc (`CurrentUser`)
- **Thay đổi hợp đồng**: Mở rộng `MeetingSeatAvailabilityDto` thêm thuộc tính non-null `is_participating: bool` (tương thích ngược).

### Response Item (`MeetingSeatAvailabilityDto`)

```json
{
  "id": 42,
  "title": "Sinh hoạt tuần 12 - Deep Learning",
  "start_time": "2026-12-20T12:00:00Z",
  "end_time": "2026-12-20T14:00:00Z",
  "max_seats": 30,
  "occupied_seats": 24,
  "available_seats": 6,
  "is_full": false,
  "is_participating": false
}
```

- Trên Web Frontend, khi người dùng chọn loại đơn `JOIN_MEETING`, danh sách chọn buổi sinh hoạt sẽ lọc `!item.is_participating` và vô hiệu hóa (`disabled`) các mục có `item.is_full === true`.
