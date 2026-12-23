# Tasks: Cài đặt Múi giờ Người dùng (User Timezone Setting)

**Input**: Design documents from `/specs/075-user-timezone-setting/`

**Prerequisites**: [plan.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/075-user-timezone-setting/plan.md), [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/075-user-timezone-setting/spec.md), [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/075-user-timezone-setting/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/075-user-timezone-setting/data-model.md), [user-timezone-api.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/075-user-timezone-setting/contracts/user-timezone-api.md)

**Organization**: Các task được nhóm theo User Story (`US1`, `US2`, `US3`) để có thể triển khai và kiểm thử độc lập từng phần.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: User Story tương ứng (`[US1]`, `[US2]`, `[US3]`)
- Mọi task đều ghi rõ đường dẫn file chính xác

---

## Phase 1: Setup (Cơ sở hạ tầng dùng chung)

**Purpose**: Bổ sung hằng số và hàm tiện ích xác thực/quy đổi múi giờ IANA ở tầng shared domain

- [X] T001 Thêm `DEFAULT_TIMEZONE = "Asia/Ho_Chi_Minh"`, hàm `validate_iana_timezone(value: str) -> str` (kiểm tra chuỗi không rỗng, thuộc `zoneinfo.available_timezones()` và khởi tạo được `ZoneInfo`), và kiểu `IanaTimezone = Annotated[str, AfterValidator(validate_iana_timezone)]` trong `backend/app/shared/domain/datetime_types.py`
- [X] T002 [P] Thêm pure helper `to_user_time(dt: datetime, user_timezone: str) -> datetime` và `parse_to_utc_for_timezone(val: Any, user_timezone: str) -> datetime | None` trong `backend/app/shared/domain/datetime_types.py`

---

## Phase 2: Foundational (Tiền đề bắt buộc cho mọi User Story)

**Purpose**: Nâng cấp Database Schema, Domain Entity, ORM Model, AuthPrincipal và Repository mapping

**⚠️ CRITICAL**: Phải hoàn thành Phase này trước khi bắt đầu các User Story

- [X] T003 Tạo Alembic migration thêm cột `timezone` (`VARCHAR(64)`, `nullable=False`, `server_default=sa.text("'Asia/Ho_Chi_Minh'")`) vào bảng `users` trong `backend/alembic/versions/` và chạy `alembic upgrade head`
- [X] T004 Thêm trường bắt buộc `timezone: str` (không `| None`, không gán giá trị default) vào `UserEntity` trong `backend/app/user/domain/entity.py`
- [X] T005 Cập nhật `UserModel` thêm cột `timezone: Mapped[str] = mapped_column(String(64), nullable=False, server_default="Asia/Ho_Chi_Minh")` và cập nhật `to_entity()` / `from_entity()` truyền `timezone` trong `backend/app/user/infrastructure/model.py`
- [X] T006 [P] Cập nhật các DTO trong `backend/app/user/application/dtos.py`: thêm `timezone: IanaTimezone = "Asia/Ho_Chi_Minh"` vào `UserBase` (kế thừa cho `UserCreate` và `UserResponse`), thêm `timezone: IanaTimezone | None = None` vào `UserUpdate` và `UserSettingsUpdate`
- [X] T007 [P] Bổ sung `timezone: str = "Asia/Ho_Chi_Minh"` vào `AuthPrincipal` trong `backend/app/core/principal.py` và nạp `timezone=user.timezone` khi khởi tạo `AuthPrincipal` trong `backend/app/core/deps.py`
- [X] T008 Kiểm tra và cập nhật các điểm khởi tạo `UserEntity` trực tiếp (nếu có trong `create_user_use_case.py`, `import_users_use_case.py`, hoặc fixtures trong `backend/tests/`) để truyền `timezone` tường minh

**Checkpoint**: Database `NOT NULL`, `UserEntity` strict, `AuthPrincipal` có sẵn `timezone` — có thể triển khai song song hoặc tuần tự các User Story.

---

## Phase 3: User Story 1 - Thiết lập và cập nhật múi giờ cá nhân trong Cài đặt (Priority: P1) 🎯 MVP

**Goal**: Người dùng xem và cập nhật được múi giờ IANA của mình trong trang Cài đặt (`PUT /users/me/settings`), từ chối múi giờ không hợp lệ, mặc định hiển thị `Asia/Ho_Chi_Minh`.

**Independent Test**: Mở `/settings` với tài khoản mặc định (hiển thị `Asia/Ho_Chi_Minh`), đổi sang `Asia/Tokyo`, lưu lại, reload trang xác nhận vẫn giữ `Asia/Tokyo`; gửi payload sai hoặc `null` vào `PUT /api/v1/users/me/settings` nhận HTTP 422.

### Implementation for User Story 1

- [X] T009 [US1] Cập nhật `update_me` trong `backend/app/user/controller.py` (cập nhật docstring, xử lý từ chối khi client gửi `"timezone": null` tường minh để không ghi `NULL` xuống DB)
- [X] T010 [US1] Cập nhật `UpdateUserUseCase` trong `backend/app/user/application/update_user_use_case.py` để lưu trường `timezone` khi được truyền vào
- [X] T011 [US1] Đồng bộ OpenAPI TypeScript types (`npm run generate:api`) cập nhật `src/types/api.generated.d.ts` trong `frontend/`
- [X] T012 [P] [US1] Tạo danh sách/helper chọn múi giờ IANA phổ biến kèm nhãn UTC offset (ví dụ `(UTC+07:00) Asia/Ho_Chi_Minh`, `(UTC+09:00) Asia/Tokyo`, ...) trong `frontend/src/features/settings/components/`
- [X] T013 [US1] Thêm trường chọn Múi giờ (`Select` có tìm kiếm) vào form cài đặt tài khoản và gọi `PUT /users/me/settings` trong `frontend/src/features/settings/components/GeneralContent.tsx`
- [X] T014 [P] [US1] Viết unit/integration test cho `UserEntity` (fail-fast khi thiếu `timezone`), `UserSettingsUpdate` validation và endpoint `PUT /api/v1/users/me/settings` trong `backend/tests/`

**Checkpoint**: User Story 1 (MVP) hoạt động độc lập hoàn chỉnh từ DB → API → UI Settings.

---

## Phase 4: User Story 2 - Nhận thông báo và nhắc nhở đúng theo múi giờ cá nhân (Priority: P2)

**Goal**: Mọi mốc thời gian trong thông báo/nhắc nhở cá nhân (lịch họp, hạn bài tập, trực nhật) được quy đổi sang múi giờ của người nhận (`user.timezone`) thay vì format trực tiếp UTC hoặc hardcode `VN_TZ`.

**Independent Test**: Đặt tài khoản user sang `Asia/Tokyo` (UTC+9), chạy `ReminderDispatcher.dispatch(...)` với `deadline` UTC và xác nhận `deadline_str` trong payload thông báo hiển thị đúng giờ UTC+9.

### Implementation for User Story 2

- [X] T015 [US2] Cập nhật `ReminderDispatcher.dispatch` trong `backend/app/reminder/application/reminder_dispatcher.py` dùng `to_user_time(deadline, user.timezone)` trước khi `strftime("%d/%m/%Y %H:%M")`
- [X] T016 [P] [US2] Rà soát và cập nhật các event handler gửi thông báo cá nhân (nếu có format thời gian) trong `backend/app/meeting/` và `backend/app/permission_request/` để quy đổi theo `user.timezone` của người nhận
- [X] T017 [P] [US2] Viết unit test kiểm tra `ReminderDispatcher` format `deadline` đúng theo `user.timezone` (bao gồm `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, và múi giờ có DST như `America/New_York`) trong `backend/tests/`

**Checkpoint**: Thông báo & nhắc nhở cá nhân hiển thị đúng giờ địa phương của từng người nhận.

---

## Phase 5: User Story 3 - Nhập liệu và tra cứu dữ liệu theo ngày/giờ chính xác theo múi giờ người dùng (Priority: P3)

**Goal**: Các truy vấn "hôm nay" hoặc diễn giải ngày/giờ thuần (không kèm offset) theo ngữ cảnh cá nhân sử dụng `current_user.timezone` thay vì hardcode `Asia/Ho_Chi_Minh`.

**Independent Test**: Gọi use case tra cứu "hôm nay" hoặc `parse_to_utc_for_timezone` với user ở múi giờ `America/New_York` (UTC-5) vào thời điểm lệch ngày so với UTC+7 và xác nhận kết quả khớp ngày địa phương của user.

### Implementation for User Story 3

- [X] T018 [P] [US3] Cập nhật các endpoint/use case tra cứu theo ngày mặc định cá nhân (như `backend/app/violation/application/get_violations_use_case.py`, `backend/app/duty/application/get_duties_use_case.py`, `backend/app/expense/application/use_cases.py`) nhận `user_timezone: str` từ `CurrentUser.timezone`
- [X] T019 [P] [US3] Viết unit test kiểm tra `parse_to_utc_for_timezone` và logic xác định ngày hiện tại theo `user_timezone` lệch ngày so với UTC+7 trong `backend/tests/`

**Checkpoint**: Toàn bộ User Stories (US1, US2, US3) hoạt động độc lập và chính xác.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Kiểm tra chất lượng, lint, type-check và xác thực đầu cuối theo `quickstart.md`

- [X] T020 Chạy toàn bộ test suite `uv run pytest tests/` và linter `uv run ruff check .` (đảm bảo rule `DTZ` pass 100%) trong `backend/`
- [X] T021 [P] Chạy build/type-check frontend (`npm run build` hoặc `tsc --noEmit`) trong `frontend/`
- [X] T022 Thực hiện kiểm thử end-to-end theo [quickstart.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/075-user-timezone-setting/quickstart.md)

---

## Dependencies & Execution Order

### Phase Dependencies
- **Setup (Phase 1)**: Chạy ngay lập tức (`T001` → `T002` có thể làm cùng lúc trên `datetime_types.py`).
- **Foundational (Phase 2)**: Phụ thuộc Phase 1 (`IanaTimezone` từ `T001`). **Chặn toàn bộ User Stories**.
- **User Story 1 (Phase 3 - P1 🎯 MVP)**: Phụ thuộc Phase 2. Có thể triển khai và release độc lập.
- **User Story 2 (Phase 4 - P2)**: Phụ thuộc Phase 2 + `to_user_time` ở `T002`. Độc lập với US1 UI.
- **User Story 3 (Phase 5 - P3)**: Phụ thuộc Phase 2 + `parse_to_utc_for_timezone` ở `T002`. Độc lập với US1 & US2.
- **Polish (Phase 6)**: Chạy sau khi hoàn tất các User Story mong muốn.

### Parallel Opportunities
- Trong Phase 2: `T006` (DTOs) và `T007` (`AuthPrincipal`) có thể chạy song song sau khi xong `T001`.
- Trong Phase 3 (US1): `T012` (helper danh sách timezone FE) và `T014` (backend tests) có thể chạy song song với `T009`/`T010`.
- Phase 4 (US2) và Phase 5 (US3) có thể làm song song bởi 2 dev khác nhau sau khi xong Phase 2.

---

## Implementation Strategy

### MVP First (User Story 1 Only)
1. Hoàn thành Phase 1 + Phase 2 (Migration `NOT NULL`, `UserEntity.timezone: str`, `AuthPrincipal`, DTOs).
2. Hoàn thành Phase 3 (US1): API `/users/me/settings` + UI chọn múi giờ ở `GeneralContent.tsx`.
3. **STOP & VALIDATE**: Kiểm thử độc lập US1 và deploy MVP.

### Incremental Delivery
4. Tiếp tục Phase 4 (US2 - Reminder & Notification formatting theo `user.timezone`).
5. Tiếp tục Phase 5 (US3 - Tra cứu ngày/giờ theo ngữ cảnh `current_user.timezone`).
6. Chạy Phase 6 (Ruff `DTZ`, `pytest`, FE build).
