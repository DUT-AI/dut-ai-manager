# Quickstart & Verification Guide: 088-monthly-title-calculation

## 1. Cấu hình môi trường

Thêm vào `.env` (tùy chọn — nếu bỏ trống thì cron vẫn chốt danh hiệu và gửi thông báo cá nhân bình thường, chỉ bỏ qua broadcast phòng Discord):

```bash
DISCORD_TITLE_ROOM_ID=<discord_channel_id>
```

## 2. Chạy Migration Database

```bash
cd backend
.venv/bin/alembic upgrade head
```

## 3. Chạy kiểm thử tự động

### Backend Unit & Architecture Tests
```bash
cd backend
.venv/bin/pytest tests/unit/report/ tests/architecture/test_architecture_fitness.py -v
.venv/bin/ruff check app/report app/user tests/unit/report/
```

### Worker Lint / Tests
```bash
cd worker
../backend/.venv/bin/ruff check worker_app/
```

### Frontend TypeScript Check
```bash
cd frontend
npx tsc --noEmit
```

## 4. Kiểm thử thủ công trên giao diện

1. Đăng nhập tài khoản quản trị (có quyền `report:read_all`) và truy cập `/dashboard/activity-reports`.
2. Chọn **Tháng/Năm** muốn kiểm tra trên thanh tiêu đề.
3. Bấm nút **Thống kê & Tính lại danh hiệu** → xác nhận **Tính lại**.
4. Xác minh:
   - Thông báo hiển thị đúng số thành viên đã xử lý và phân bổ 4 bậc danh hiệu.
   - Tab **Chi tiết** và tab **Danh hiệu** hiển thị khớp hoàn toàn về giờ hoạt động, điểm tổng ròng và số vi phạm.
   - Các vi phạm ngoài điểm danh (`HOMEWORK_OVERDUE`, `DUTY_OVERDUE`, `MEETING_EVAL_OVERDUE`, `MANUAL`) được trừ đúng trọng số phạt vào cột **Vi phạm** và **Điểm tổng**.
5. Đăng nhập tài khoản thành viên thường (không có `report:read_all`) → nút **Thống kê & Tính lại danh hiệu** không hiển thị và gọi trực tiếp `POST /api/v1/reports/recalculate-monthly-stats` trả về `403`.
