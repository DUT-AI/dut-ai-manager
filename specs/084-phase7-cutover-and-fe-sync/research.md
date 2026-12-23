# Nghiên cứu Kỹ thuật (Phase 0): PHA 7 — Cutover Gate, Concurrency & Đồng bộ Frontend

**Feature**: `084-phase7-cutover-and-fe-sync` | **Date**: 2026-12-19

## 1. Dọn sạch 100% Tồn đọng Hiến pháp v1.15.0 trên Toàn bộ `backend/app/`

- **Decision**: Xử lý dứt điểm toàn bộ các dòng `# noqa`, `hasattr`, `getattr`, `class Config:` còn sót lại từ Pha 2–3 (trước khi ban hành Nguyên tắc XX) tại:
  1. `app/auth/application/event_handlers/on_account_created.py` & `on_password_reset_requested.py`: bắt ngoại lệ SMTP/I/O cụ thể `(smtplib.SMTPException, OSError, TimeoutError)` thay cho `Exception` + `# noqa: BLE001`.
  2. `app/auth/application/commands/authenticate_zalo_phone.py`: bắt `(httpx.HTTPError, ValueError, KeyError)` thay cho `# noqa: BLE001`.
  3. `app/auth/infrastructure/token_verifier.py`: bắt `(jwt.PyJWTError, ValueError, KeyError, TypeError)` thay cho `# noqa: BLE001`.
  4. `app/user/application/commands/import_users.py` & `update_user.py`: tách helper nhỏ giảm độ phức tạp (`C901`), bắt `(DomainError, ValueError, KeyError)` thay `# noqa`.
  5. `app/shared/application/response.py`: đổi `class Config:` cũ của `UserInfoResponse` sang `model_config = ConfigDict(from_attributes=True)`.
  6. `app/shared/domain/datetime_types.py`: thay `datetime.strptime(val, fmt) # noqa: DTZ007` bằng gắn `.replace(tzinfo=...)` hoặc `strptime` chuẩn hóa UTC không dùng `# noqa`.
  7. `app/shared/infrastructure/` (`outbox_model.py`, `notification/web_push_channel.py`, `notification/in_app_channel.py`, `tts_service.py`, `sqlalchemy_query_builder.py`, `audio_utils.py`): xóa toàn bộ `# noqa`, thay `hasattr`/`getattr` bằng kiểu tĩnh tường minh (và xóa `sqlalchemy_query_builder.py` nếu không còn module nào dùng).
- **Rationale**: Đảm bảo tiêu chí nghiệm thu tuyệt đối `0 # noqa`, `0 class Config:`, `0 hasattr`/`getattr`, `0 # type: ignore` trên toàn bộ `backend/app/`.

## 2. Concurrency & Resilience Suite (`tests/integration/phase7/`)

- **Decision**: Xây dựng bộ kiểm thử chịu tải và phục hồi sự cố trên PostgreSQL thật (`127.0.0.1:5444`):
  1. **Seat Contention (20–50 concurrent requests)**:
     - Kịch bản `JOIN_MEETING`: tạo buổi sinh hoạt còn đúng 1 ghế trống, bắn đồng thời 25 yêu cầu `SubmitPermissionRequestCommandHandler` (25 user khác nhau, mỗi request dùng `AsyncContainer` request scope độc lập) qua `asyncio.gather(..., return_exceptions=True)` $\rightarrow$ xác nhận **chính xác 1** thành công (`APPROVED`, ghi danh vào buổi họp), **24** bị từ chối với `CapacityExceededError`, ghế trống = `0`, tổng số bản ghi `permission_requests` = `1`.
     - Kịch bản `CHANGE_MEETING`: 20 học viên đang ở buổi A cùng bắn đồng thời yêu cầu chuyển sang buổi B (chỉ còn 1 ghế trống) $\rightarrow$ **chính xác 1** chuyển sang B thành công, **19** học viên còn lại giữ nguyên ghế ở buổi A (0 ai bị mất cả 2 buổi).
  2. **Outbox Resilience (Simulated Discord / Redis Outage)**:
     - Giả lập kênh Discord lỗi mạng (`OSError`/`ConnectionError`) ở 2 lần chạy đầu của `OutboxRelayRunner`, xác nhận sự kiện ở trạng thái `PENDING` tăng `attempt_count` với `next_attempt_at` backoff; lần 3 khôi phục kênh Discord $\rightarrow$ gửi bù thành công 100%, chuyển `COMPLETED`, tổng số lần gửi thành công đúng 1 (0 trùng lặp).
     - Giả lập mất kết nối Redis của Leader Worker $\rightarrow$ Worker dự phòng tiếp quản quyền Leader chạy Cron mà không chạy trùng.
- **Rationale**: Xác minh thực chứng độ bền của khóa `FOR UPDATE` + `AsyncUnitOfWork` + `OutboxRelayRunner` dưới tranh chấp cao.

## 3. Đồng bộ OpenAPI $\rightarrow$ Web Frontend (`frontend/`)

- **Decision**:
  - Xuất `openapi.json` trực tiếp từ `create_app().openapi()` (hoặc khởi động tạm `uvicorn` trên cổng `8001` rồi chạy `npm run generate:api` trong `frontend/`) để cập nhật `frontend/src/types/api.generated.d.ts`.
  - Rà soát và đồng bộ các features chịu ảnh hưởng của REST API v2 trên `frontend/src/features/`:
    - `violations/` (hiển thị sổ cái `CHARGE`/`WAIVER`, cập nhật xóa sang `POST /violations/{entry_id}/waive` & `POST /violations/bulk-waive`).
    - `activity/` hoặc `bonus-points` (cập nhật hoàn tác sang `POST /bonus-points/{entry_id}/reverse`).
    - `meeting/` & `permission-request` / `trash/` (hiển thị cột/badge `status` của đơn xin phép `SUBMITTED`/`APPROVED`/`REJECTED`/`CANCELLED`, cập nhật hủy đơn sang `POST /permissions/{id}/cancel` và nút `approve`/`reject` cho Admin).
    - Kiểm tra và sửa toàn bộ lỗi TypeScript phát sinh ở bất kỳ feature nào khác (`users`, `rbac`, `teams`, `homework`, `duty`, `billing`, `expense`, `notification`, `academic-report`, `chatbot`, `dashboard`) để `npx tsc -b && npm run build` đạt 0 lỗi.
- **Rationale**: Tuân thủ tuyệt đối Hiến pháp XVI (Backend OpenAPI là nguồn chân lý duy nhất cho TypeScript types trên Frontend).

## 4. E2E Smoke Test Đầu-Cuối (`tests/integration/phase7/test_e2e_smoke_cutover.py`)

- **Decision**: Viết kịch bản Smoke Test chạy xuyên suốt FastAPI Gateway (`httpx.AsyncClient` + `ASGITransport`) + Worker Outbox Relay trên PostgreSQL thật:
  - Tạo user $\rightarrow$ Worker tạo account + role $\rightarrow$ đăng nhập nhận JWT $\rightarrow$ tạo team $\rightarrow$ tạo meeting & homework & duty $\rightarrow$ gửi đơn `JOIN_MEETING` (auto-approve) & `OTHER` (manual approve) & hủy đơn $\rightarrow$ kích hoạt sự kiện vi phạm + gỡ phạt `waive` + cộng & hoàn tác `bonus_point` $\rightarrow$ tạo hóa đơn `billing` + webhook SePay $\rightarrow$ truy vấn `report` & gửi tin nhắn `chatbot` (xác nhận Principal isolation).
- **Rationale**: Xác minh toàn bộ 16/16 modules giao tiếp trơn tru qua HTTP + Outbox + PostgreSQL trước khi chính thức đóng đợt đại tu.
