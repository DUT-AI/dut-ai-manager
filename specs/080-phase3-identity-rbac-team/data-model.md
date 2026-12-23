# Mô hình Dữ liệu (Phase 1): PHA 3 — Tầng Đáy (`user`, `rbac`, `team`, `auth`)

**Feature**: `080-phase3-identity-rbac-team` | **Date**: 2026-12-16

> Lưu ý: Không tạo Alembic migration mới ở Pha 3 — toàn bộ bảng (`users`, `monthly_stats`, `roles`, `permissions`, `role_permissions`, `role_api_keys`, `user_roles`, `teams`, `team_members`, `accounts`, `outbox_events`) đã tồn tại và ở trạng thái chuẩn sau Pha 1 (`053_violation_bonus_ledgers`).

---

## 1. Module `user` (Tier 1 — `depends_on: []`)

### Aggregate & Domain Entities
- **`User(AggregateRoot[int])`** (`app/user/domain/entity.py`):
  - `id: int | None`
  - `name: str` (không rỗng, tối đa 255 ký tự)
  - `email: str` (chuẩn hóa lowercase, duy nhất)
  - `phone_number: str | None`
  - `timezone: str` (IANA timezone hợp lệ qua `zoneinfo.ZoneInfo`, mặc định `"Asia/Ho_Chi_Minh"`)
  - `status: UserStatus` (`ACTIVE` | `INACTIVE`)
  - `discord_id: str | None`
  - `check_in_card_code: str | None` (duy nhất nếu có)
  - `zalo_id: str | None`, `zalo_bot_id: str | None`, `zalo_bind_code: str | None`
  - `avatar_url: str | None`
  - Hành vi miền:
    - `register(...)`: khởi tạo User và gọi `record_event(UserRegisteredEvent(...))`.
    - `update_profile(...)`: cập nhật tên, SĐT, liên hệ; nếu `timezone` thay đổi thì gọi `record_event(UserTimezoneUpdatedEvent(...))`.
    - `update_avatar(avatar_url: str)`: cập nhật đường dẫn ảnh đại diện.
    - `deactivate()`: chuyển `status = UserStatus.INACTIVE`, gọi `record_event(UserDeactivatedEvent(...))`.
- **`UserMonthlyStats`** (`app/user/domain/monthly_stats.py`): Giữ nguyên thực thể/bảng `monthly_stats` thuộc `user` (chỉ đọc/tổng hợp, không import module khác).

### ORM Model (Isolated)
- **`UserModel`** (`users`): Giữ nguyên các cột hiện tại, **XÓA SẠCH** mọi `relationship(...)` tới `RoleModel`, `AccountModel`, `ViolationModel`, `TeamMemberModel`, `MeetingParticipant`, `BonusPointModel`.
- **`UserMonthlyStatsModel`** (`monthly_stats`): Giữ nguyên mapping bảng `monthly_stats`, không import ORM module khác.

---

## 2. Module `rbac` (Tier 2 — `depends_on: ["user"]`)

### Aggregate & Domain Entities
- **`Role(AggregateRoot[int])`** (`app/rbac/domain/entity.py`):
  - `id: int | None`
  - `name: str` (duy nhất, không rỗng)
  - `description: str | None`
  - `permission_ids: set[int]`
  - Hành vi miền: `update_info(...)`, `grant_permission(permission_id)`, `revoke_permission(permission_id)`.
- **`Permission`** (`permissions`): `id`, `name` (duy nhất, dạng `resource:action` hoặc tên chuẩn), `description`, `resource`, `action`.
- **`RoleApiKey`** (`role_api_keys`): `id`, `name`, `key_hash`, `prefix` (6 ký tự đầu `sk-...`), `is_active`, `role_id`, `is_deleted`.
- **`UserRoleAssignment`** (`user_roles`): `user_id: int`, `role_id: int`.

### ORM Models (Isolated)
- **`RoleModel`** (`roles`): Chỉ giữ `relationship` nội bộ tới `RolePermissionModel` và `RoleApiKeyModel`; **XÓA** `relationship("UserModel")`.
- **`PermissionModel`** (`permissions`): Chỉ giữ `relationship` nội bộ tới `RolePermissionModel`.
- **`RolePermissionModel`** (`role_permissions`): Liên kết `roles.id` và `permissions.id`.
- **`RoleApiKeyModel`** (`role_api_keys`): Liên kết `roles.id`.
- **`UserRoleModel`** (`user_roles`): **Di chuyển từ `user` sang `rbac`**. Cột `user_id: Mapped[int] = mapped_column(Integer, index=True)`, `role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), index=True)`. Không import `UserModel`.

---

## 3. Module `team` (Tier 2 — `depends_on: ["user"]`)

### Aggregate & Domain Entities
- **`Team(AggregateRoot[int])`** (`app/team/domain/entity.py`):
  - `id: int | None`
  - `team_name: str` (duy nhất, không rỗng)
  - `member_ids: set[int]`
  - Hành vi miền: `rename(team_name)`, `replace_members(member_ids)`, `add_member(user_id)`, `remove_member(user_id)`.

### ORM Models (Isolated)
- **`TeamModel`** (`teams`): Chỉ giữ `relationship` nội bộ tới `TeamMemberModel` (`cascade="all, delete-orphan"`).
- **`TeamMemberModel`** (`team_members`): `team_id: Mapped[int] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True)`, `user_id: Mapped[int] = mapped_column(Integer, primary_key=True)`. **XÓA** `relationship("UserModel")` và `from app.user.infrastructure.model import UserModel`.
- Khi trả về danh sách thành viên có `user_name`, `email`, `avatar_url`, QueryHandler của `team` gọi `UserQueryPort.get_summaries_by_ids(member_ids)` từ `app.user.contracts`.

---

## 4. Module `auth` (Tier 3 — `depends_on: ["user", "rbac"]`)

### Aggregate & Domain Entities
- **`Account(AggregateRoot[int])`** (`app/auth/domain/entity.py`):
  - `id: int | None`
  - `user_id: int` (duy nhất)
  - `hash_password: str`
  - `is_deleted: bool`
  - Hành vi miền:
    - `create_for_user(user_id, email, hash_password, temporary_password)` $\rightarrow$ `record_event(AccountCreatedEvent(...))`.
    - `change_password(new_hash_password)`.
    - `reset_password(email, new_hash_password, temporary_password, expires_at)` $\rightarrow$ `record_event(PasswordResetRequestedEvent(...))`.

### ORM Model (Isolated)
- **`AccountModel`** (`accounts`): `id`, `hash_password`, `user_id: Mapped[int | None] = mapped_column(Integer, unique=True, index=True, default=None)`, audit/soft-delete columns. **XÓA** `relationship("UserModel")` và `from app.user.infrastructure.model import UserModel`.

### Quy tắc Bảo mật & Dữ liệu
- Mật khẩu băm bằng `bcrypt` / `passlib` qua `app/utils/password.py`.
- JWT Access Token & Refresh Token ký và xác thực qua `TokenService` (chứa `sub=str(user_id)`, `type="access"|"refresh"`, `exp` UTC).
- `TokenVerifierPort.resolve_principal_from_token(access_token)` giải mã JWT, kiểm tra `UserQueryPort.get_summary(user_id)` (bắt buộc `is_active == True`) và tải quyền mới nhất qua `RbacQueryPort.get_user_authorization(user_id)` (hoặc kết hợp claims) để trả về `AuthPrincipal` bất biến.
