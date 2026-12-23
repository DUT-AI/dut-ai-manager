# Research & Technical Decisions: 088-monthly-title-calculation

**Date**: 2026-12-21 | **Spec**: [spec.md](./spec.md)

## Decision 1 — Lưu `violation_penalty_points` trên `monthly_user_stats`

- **Decision**: Bổ sung cột `violation_penalty_points INTEGER NOT NULL DEFAULT 0` vào bảng `monthly_user_stats` (Alembic migration `056_add_violation_penalty_points_to_monthly_stats.py`), backfill giá trị ban đầu bằng `2 * late_count + 5 * absent_count` cho các bản ghi lịch sử trước khi chạy recalculate.
- **Rationale**:
  - Trước đây `TitleReadModel.get_titles_report()` chỉ có `total_bonus_points`, `late_count`, `absent_count` nên không thể tính ra `total_score = total_bonus_points - violation_penalty_points` nếu không join lại bảng `violations` mỗi lần đọc.
  - Lưu sẵn `violation_penalty_points` giúp `GET /reports/titles` đọc nhanh O(N) trực tiếp từ `monthly_user_stats`, đảm bảo snapshot lịch sử tháng đã chốt luôn nhất quán và khớp 100% với công thức tại thời điểm chốt.
- **Alternatives Considered**:
  - *Tính động `violation_penalty_points` bằng subquery trên `violations` trong `TitleReadModel`*: Tăng tải đọc và có thể lệch với `assigned_title` đã chốt nếu dữ liệu gốc bị chỉnh sửa sau đó mà chưa bấm tính lại.

## Decision 2 — Bảng trọng số phạt vi phạm SSOT (`VIOLATION_PENALTY_WEIGHTS`)

- **Decision**: Định nghĩa hằng số bất biến trong `backend/app/report/domain/title_scoring.py` (pure Python, không import tầng ngoài):
  - `MEETING_ABSENCE`: `5`
  - `HOMEWORK_OVERDUE`: `3`
  - `DUTY_OVERDUE`: `3`
  - `MEETING_LATE`: `2`
  - `MEETING_EVAL_OVERDUE`: `2`
  - Default (`MANUAL`, `LEGACY_IMPORT`, hoặc mọi `CHARGE` khác chưa có `WAIVER`): `2`
- **Rationale**:
  - Phân bậc rõ mức độ nghiêm trọng: vắng buổi sinh hoạt (`-5`) > quên bài tập / quên trực nhật (`-3`) > đi trễ / quên đánh giá / vi phạm thủ công (`-2`).
  - Dùng cùng một bảng trọng số cho cả SQL aggregation (trong `SqlMonthlyStatsRecalculator`) và Python computation (trong `ParticipationReadModel._compute_participation_stats`), tránh sai lệch giữa tab **Chi tiết** và tab **Danh hiệu**.
- **Alternatives Considered**:
  - *Chỉ trừ điểm đi trễ/vắng*: Bị loại vì yêu cầu nghiệp vụ đã chốt (FR-006) yêu cầu mọi vi phạm `CHARGE` đang hiệu lực đều trừ trực tiếp vào `total_score`.

## Decision 3 — Lập lịch Worker Cron `00:05` ngày `1` hàng tháng (`Asia/Ho_Chi_Minh`)

- **Decision**: Đăng ký `cron(cron_monthly_title_finalize, name="cron_monthly_title_finalize", hour=17, minute=5, second=0, run_at_startup=False)` trong `worker/worker_app/settings.py` (tương ứng `00:05` giờ Việt Nam `UTC+7` mỗi ngày). Bên trong `FinalizePreviousMonthTitlesCommandHandler.execute()`:
  1. Lấy `now_vn = datetime.now(UTC).astimezone(_VN_TZ)`.
  2. Nếu `now_vn.day != 1` (trừ khi truyền `force=True` trong test/manual trigger) → bỏ qua ngay (no-op).
  3. Tính `(prev_month, prev_year)` từ `now_vn.replace(day=1) - timedelta(days=1)`.
  4. Dùng khóa Redis idempotent theo tháng (`dut_ai:worker:cron:monthly_title_finalize:{prev_year}-{prev_month:02d}`, TTL 48h) kết hợp `run_leader_cron` để đảm bảo dù có nhiều worker hoặc restart trong ngày 1 cũng chỉ chốt và gửi thông báo **đúng 1 lần**.
- **Rationale**:
  - `arq.cron` chạy theo UTC; `00:05` ngày `1` giờ Việt Nam rơi vào `17:05 UTC` ngày cuối tháng trước (28, 29, 30 hoặc 31 tùy tháng và năm nhuận). Việc chạy nhẹ ở `17:05 UTC` mỗi ngày rồi kiểm tra `now_vn.day == 1` tránh hoàn toàn lỗi thiếu tháng 28/29/30 ngày.
- **Alternatives Considered**:
  - *Hardcode `day=1, hour=0, minute=5`*: Sai lệch 7 tiếng (thành `07:05` giờ VN).
  - *Hardcode `day={28,29,30,31}, hour=17, minute=5`*: Vẫn cần kiểm tra `now_vn.day == 1` bên trong, phức tạp hơn mà không có lợi ích thêm.

## Decision 4 — Cơ chế gửi thông báo chốt danh hiệu (Cá nhân + Discord)

- **Decision**:
  - **Thông báo cá nhân**: Dùng `AsyncNotificationDispatcher.dispatch(NotificationPayload(...))` với `category=NotificationCategory.SYSTEM` (hoặc `BONUS_POINT` cho `Tích cực`, `VIOLATION` cho `Hoạt động kém`, `SYSTEM` cho `Bình thường`/`Chưa hoạt động` để tận dụng đúng custom Discord emoji đã phân loại trước đó), `action_url="/dashboard/activity-reports"`.
  - **Thông báo tổng kết phòng Discord**: Thêm biến cấu hình `DISCORD_TITLE_ROOM_ID: str = ""` trong `backend/app/core/config.py` (và `.env.template`). Nếu có cấu hình, gọi `AsyncNotificationDispatcher.dispatch_room(channel_id=settings.DISCORD_TITLE_ROOM_ID, payload=...)` với embed liệt kê tổng số thành viên, số lượng từng bậc danh hiệu và danh sách top thành viên **Tích cực**. Nếu chưa cấu hình `DISCORD_TITLE_ROOM_ID`, ghi log warning và bỏ qua gọn gàng (không làm fail job chốt danh hiệu).
  - **Cô lập lỗi thông báo**: Việc chốt dữ liệu `monthly_user_stats` được commit xong trước khi phát thông báo; lỗi gửi thông báo cho 1 user không rollback kết quả chốt danh hiệu và không chặn các user còn lại.
- **Rationale**:
  - Tận dụng 100% hạ tầng `AsyncNotificationDispatcher` + custom guild emoji đã được xây dựng và kiểm thử trước đó.
  - Tránh mất kết quả chốt danh hiệu nếu Discord API tạm lỗi.
