# Research: Cài đặt Múi giờ Người dùng (User Timezone Setting)

**Feature**: `075-user-timezone-setting` | **Date**: 2026-12-03

## 1. Chuẩn lưu trữ & biểu diễn múi giờ

- **Decision**: Lưu trữ mã múi giờ chuẩn **IANA Time Zone** (`String(64)`) — ví dụ `"Asia/Ho_Chi_Minh"`, `"Asia/Tokyo"`, `"America/New_York"`. Không lưu số offset cố định (`+7`, `-5`).
- **Rationale**:
  - Python 3.12+ tích hợp sẵn `zoneinfo.ZoneInfo` và `zoneinfo.available_timezones()` trong standard library, không cần thư viện ngoài (`pytz`).
  - Hỗ trợ chính xác hoàn toàn quy ước giờ mùa hè (DST) ở các quốc gia như Mỹ, châu Âu, Úc.
  - Khớp với chuẩn trình duyệt (`Intl.DateTimeFormat().resolvedOptions().timeZone` và `dayjs.tz`).
- **Alternatives considered**:
  - *Lưu integer offset (phút hoặc giờ)*: Bị loại vì sai 1 giờ khi chuyển mùa DST và không phân biệt được các vùng có cùng offset nhưng khác quy tắc lịch sử.

## 2. Thiết kế Database Migration & Tầng Domain (Strict Non-Null / Zero Fallback)

- **Decision**:
  - **Database (`users` table)**: Thêm cột `timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Ho_Chi_Minh'` qua Alembic migration (`nullable=False`, `server_default='Asia/Ho_Chi_Minh'`).
  - **Domain (`UserEntity`)**: Thêm thuộc tính bắt buộc `timezone: str` — **không** khai báo `| None = None` và **không** gán giá trị mặc định trong `UserEntity`.
  - **Application / Write DTOs**: `UserCreate` có mặc định `timezone: str = "Asia/Ho_Chi_Minh"` (kèm validator IANA) để API tạo user hoặc import user mới khi không truyền vẫn có giá trị hợp lệ trước khi khởi tạo `UserEntity`. `UserSettingsUpdate` và `UserUpdate` nhận `timezone: str | None = None` (chỉ để biểu diễn optional field khi PATCH/PUT, có validator IANA nếu được gửi lên).
- **Rationale**:
  - Tuân thủ tuyệt đối **Nguyên tắc XIV (No Fake Optionals & Fail-Fast Parameter Contracts)** và **Nguyên tắc XIX (Zero Fallback Logic)** trong `constitution.md`: Domain Entity không chứa fallback ngầm; nếu thiếu `timezone` khi tạo `UserEntity`, hệ thống fail-fast ngay lập tức.
  - Dữ liệu cũ trong DB được backfill tự động nhờ `server_default` của migration, đảm bảo 0% bản ghi `NULL`.
- **Alternatives considered**:
  - *Cho phép `timezone: str | None = None` ở DB và Domain, rồi dùng property `effective_timezone` fallback về `"Asia/Ho_Chi_Minh"`*: Bị loại theo yêu cầu người dùng và Nguyên tắc XIV/XIX.

## 3. Tái cấu trúc xử lý Datetime ở Backend (`datetime_types.py` & các module liên quan)

- **Decision**:
  - Giữ nguyên chuẩn lưu trữ & so sánh **UTC-aware** (`DateTime(timezone=True)`) trên toàn bộ DB.
  - Nâng cấp `backend/app/shared/domain/datetime_types.py`:
    - Bổ sung `DEFAULT_TIMEZONE = "Asia/Ho_Chi_Minh"` và `VN_TZ = ZoneInfo(DEFAULT_TIMEZONE)`.
    - Bổ sung hàm pure helper `to_user_time(dt: datetime, user_timezone: str) -> datetime` (chuyển UTC-aware datetime sang `ZoneInfo(user_timezone)`, dùng thay cho việc gọi cứng `VN_TZ` ở các luồng cá nhân).
    - Bổ sung hàm `parse_to_utc_for_timezone(val: Any, tz_name: str) -> datetime | None` (hoặc tham số tường minh `default_tz: ZoneInfo`) cho các endpoint/use case cần diễn giải input ngày/giờ thuần theo ngữ cảnh user.
    - Bổ sung validator tái sử dụng `validate_iana_timezone(value: str) -> str` (kiểm tra `ZoneInfo(value)` và `value in available_timezones()`).
  - Phân tách 2 ngữ cảnh sử dụng timezone ở BE:
    1. **Ngữ cảnh Cá nhân (Dùng `user.timezone`)**:
       - `app/reminder/application/reminder_dispatcher.py`: Quy đổi `deadline` sang `ZoneInfo(user.timezone)` trước khi `strftime("%d/%m/%Y %H:%M")` (hiện tại đang format trực tiếp UTC).
       - Các notification/event handler gửi tin nhắn cá nhân có chứa giờ họp/hạn chót cho từng user.
       - Các use case tra cứu "hôm nay" hoặc lọc theo ngày cá nhân (`get_violations_use_case.py`, `get_duties_use_case.py`, `expense/use_cases.py`, v.v.) khi truyền `user_timezone` từ `CurrentUser` / `UserEntity`.
    2. **Ngữ cảnh Tổ chức / Hệ thống (Giữ `Asia/Ho_Chi_Minh`)**:
       - `app/core/scheduler.py` (APScheduler cron triggers toàn hệ thống: `23:59`, `00:01`, `03:00`).
       - Quy định giờ trực nhật cố định 22:00 của CLB (`submit_duty_evidence_use_case.py`) và thống kê tháng toàn hệ thống (`monthly_stats_repository.py`).
- **Rationale**: Tách bạch ngữ cảnh cá nhân vs. hệ thống giúp không làm sai lệch lịch chạy cron chung của tổ chức, đồng thời sửa được lỗi hiển thị giờ UTC ở `ReminderDispatcher`.

## 4. Đồng bộ AuthPrincipal / Phiên đăng nhập & Frontend

- **Decision**:
  - Bổ sung `timezone: str = "Asia/Ho_Chi_Minh"` (hoặc bắt buộc khi `PrincipalType.USER`) vào `AuthPrincipal` trong `backend/app/core/principal.py` và populate từ `UserModel.timezone` trong `AuthMiddleware` / dependency xác thực để mọi controller có sẵn `current_user.timezone` mà không cần query lại DB.
  - Ở Frontend (`frontend/src/features/settings/components/GeneralContent.tsx`), thêm mục chọn **Múi giờ (Timezone)** sử dụng `Select` có tìm kiếm (hiển thị kèm UTC offset hiện tại và tên múi giờ phổ biến / IANA), gọi `PUT /users/me/settings`.
  - Sau khi cập nhật, invalidate query user/profile để store/UI cập nhật ngay lập tức.
  - Đồng bộ lại TypeScript types qua script sinh OpenAPI types của dự án (tuân thủ Nguyên tắc XVI).
