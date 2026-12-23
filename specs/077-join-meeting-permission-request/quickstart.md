# Hướng dẫn kiểm thử & xác thực nhanh: Đơn Xin Tham Gia Buổi Sinh Hoạt (`JOIN_MEETING`)

**Feature**: `077-join-meeting-permission-request` | **Date**: 2026-12-16

---

## 1. Điều kiện tiên quyết

- Backend đang chạy hoặc môi trường Python test (`pytest`) đã cài đặt tại `backend/`.
- Frontend đã cài đặt dependencies tại `frontend/` (`node_modules/`).
- Tài liệu tham chiếu:
  - Mô hình dữ liệu & quy tắc: [data-model.md](./data-model.md)
  - Hợp đồng API: [contracts/api-contract.md](./contracts/api-contract.md)

---

## 2. Xác thực Backend (Unit & Integration Tests)

Chạy kiểm thử đơn vị và tích hợp cho `JoinMeetingStrategy`, `CreatePermissionRequestUseCase`, `DeletePermissionRequestUseCase`, `RestorePermissionRequestUseCase`, `GetUpcomingMeetingsWithSeatsUseCase` và `MeetingParticipantJoinedNotificationHandler`:

```bash
cd backend
pytest tests/ -k "join_meeting or permission or upcoming_meetings" -v
```

Kiểm tra lint & type safety (đặc biệt tuân thủ Ruff `DTZ` không dùng naive datetime):

```bash
cd backend
ruff check app/permission_request app/meeting app/core/events.py
```

### Kịch bản xác thực bắt buộc phải pass

1. **Happy path (Auto-Approve)**: User chưa thuộc buổi M (tương lai, còn chỗ) gửi đơn `JOIN_MEETING` -> đơn được lưu, user được thêm vào `meeting_participants` với `role=TRAINEE`, `attendance_status=NOT_CHECKED_IN`, sự kiện `MeetingParticipantJoined` và `PermissionRequestCreated` được phát.
2. **Đã có mặt trong buổi**: User đã là participant của buổi M gửi đơn `JOIN_MEETING` -> trả lỗi `400`.
3. **Buổi đã bắt đầu / kết thúc**: Gửi đơn khi `now >= meeting.start_time` -> trả lỗi `400`.
4. **Hết chỗ ngồi**: Buổi M có `available_seats == 0` -> trả lỗi `400`.
5. **Ghế trống nhờ đơn vắng (`ABSENCE`)**: Buổi M đủ `MAX_SEATS` người nhưng có 1 người có đơn `ABSENCE` hợp lệ -> gửi đơn `JOIN_MEETING` thành công.
6. **Không ảnh hưởng buổi khác**: User đang ở buổi A, gửi đơn `JOIN_MEETING` vào buổi B -> user vẫn giữ nguyên tư cách tham gia ở buổi A và được thêm vào buổi B.
7. **Hoàn tác khi xóa đơn (`on_deleted`)**: Xóa đơn khi buổi M chưa bắt đầu & user chưa điểm danh -> user bị gỡ khỏi buổi M; nếu đã bắt đầu hoặc đã điểm danh -> trả lỗi `400`.
8. **Thông báo văn bản thuần**: Payload thông báo gửi đi không chứa ký tự markdown thô (`**`, `*`, `` ` ``).

---

## 3. Đồng bộ OpenAPI & Xác thực Web Frontend

Khi Backend đang chạy cục bộ (mặc định `http://127.0.0.1:8001`), sinh lại kiểu TypeScript tự động từ OpenAPI:

```bash
cd frontend
npm run generate:api
```

Kiểm tra biên dịch TypeScript và build production:

```bash
cd frontend
npx tsc -b
npm run build
```

### Kịch bản xác thực thủ công trên Web UI

1. Mở trang Quản lý Đơn xin phép (`/dashboard/permissions`) và trang Hồ sơ cá nhân (modal tạo đơn).
2. Nhấn tạo đơn mới, chọn loại **Xin tham gia buổi sinh hoạt**:
   - Xác minh chỉ hiển thị dropdown chọn buổi sinh hoạt (không có ô buổi hiện tại, không có ô thời gian).
   - Xác minh các buổi mà tài khoản đang tham gia không xuất hiện trong danh sách chọn.
   - Xác minh số ghế còn lại (`Còn X/Y chỗ`) hiển thị rõ ràng và buổi hết chỗ bị disable.
3. Chọn một buổi còn chỗ, nhập lý do và gửi đơn -> Xác minh thông báo thành công, đơn hiển thị nhãn màu `cyan` ("Xin tham gia buổi sinh hoạt") trong bảng, lọc theo loại đơn hoạt động chính xác và Drawer chi tiết hiển thị đầy đủ thông tin buổi sinh hoạt.
4. Vào trang chi tiết buổi sinh hoạt đích -> Xác minh tài khoản vừa gửi đơn đã xuất hiện trong danh sách người tham gia.
