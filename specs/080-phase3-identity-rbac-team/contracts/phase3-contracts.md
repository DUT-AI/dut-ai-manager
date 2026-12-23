# Hợp đồng Giao diện & API (Phase 1): PHA 3 (`user`, `rbac`, `team`, `auth`)

**Feature**: `080-phase3-identity-rbac-team` | **Date**: 2026-12-16

---

## 1. Module Public Contracts (`contracts.py` — Cập nhật mở rộng an toàn)

### `app/user/contracts.py` (Tier 1)
Giữ nguyên toàn bộ DTO và Event đã khóa ở Pha 1, bổ sung 2 phương thức truy vấn cho `UserQueryPort` để phục vụ `auth` mà không cần import repository:
- `get_summary(user_id: int) -> UserSummaryDto | None`
- `get_summaries_by_ids(user_ids: Sequence[int]) -> dict[int, UserSummaryDto]`
- `get_contact(user_id: int) -> UserContactDto | None`
- `list_active_user_ids() -> list[int]`
- *(Mở rộng Pha 3)* `get_summary_by_email(email: str) -> UserSummaryDto | None`
- *(Mở rộng Pha 3)* `get_summary_by_phone_numbers(phone_numbers: Sequence[str]) -> UserSummaryDto | None`

Events: `UserRegisteredEvent`, `UserDeactivatedEvent`, `UserTimezoneUpdatedEvent`.

### `app/rbac/contracts.py` (Tier 2)
Giữ nguyên DTOs (`RoleSummaryDto`, `ActorAuthorizationDto`, `ApiKeyPrincipalDto`) và Ports:
- `RbacQueryPort`:
  - `get_user_authorization(user_id: int) -> ActorAuthorizationDto`
  - `verify_api_key(raw_api_key: str) -> ApiKeyPrincipalDto | None`
- `RbacAssignmentPort`:
  - `assign_default_role(user_id: int) -> None`
  - *(Mở rộng Pha 3)* `set_user_roles(user_id: int, role_ids: Sequence[int]) -> None`

### `app/team/contracts.py` (Tier 2)
Giữ nguyên `TeamSummaryDto` và `TeamQueryPort`:
- `get_team(team_id: int) -> TeamSummaryDto | None`
- `get_teams_by_ids(team_ids: Sequence[int]) -> dict[int, TeamSummaryDto]`
- `get_user_team_ids(user_id: int) -> list[int]`

### `app/auth/contracts.py` (Tier 3)
Giữ nguyên `AuthenticatedSessionDto`, `TokenVerifierPort`, `AccountCreatedEvent`, `PasswordResetRequestedEvent`:
- `TokenVerifierPort.resolve_principal_from_token(access_token: str) -> AuthPrincipal | None`

---

## 2. REST API Contracts (Gắn trên `app/main.py` với prefix `/api/v1`)

Mọi endpoint đều bọc trong `ApiResponse[T]`, lỗi nghiệp vụ được Global Exception Handler dịch tự động từ `DomainError`:
- `AuthenticationRequiredError` $\rightarrow$ `401`
- `ForbiddenError` $\rightarrow$ `403`
- `EntityNotFoundError` $\rightarrow$ `404`
- `ResourceConflictError` / `ConcurrencyConflictError` $\rightarrow$ `409`
- `ValidationDomainError` / `BusinessRuleViolationError` $\rightarrow$ `400` / `422`

### A. `user` (`/api/v1/users`)
| Method | Path | Handler (CQRS) | Mô tả |
|---|---|---|---|
| `GET` | `/users` | `ListUsersQueryHandler` | Danh sách người dùng phân trang, tìm kiếm, lọc trạng thái |
| `GET` | `/users/options` | `ListUserOptionsQueryHandler` | Danh sách rút gọn `(id, name, email, avatar_url)` cho dropdown |
| `GET` | `/users/template` | Static / Generator | Tải tệp mẫu Excel/CSV import người dùng |
| `GET` | `/users/{user_id}` | `GetUserByIdQueryHandler` | Chi tiết hồ sơ người dùng |
| `POST` | `/users` | `CreateUserCommandHandler` | Tạo người dùng mới + ghi `UserRegisteredEvent` vào Outbox |
| `POST` | `/users/import` | `ImportUsersCommandHandler` | Import hàng loạt người dùng + ghi `UserRegisteredEvent` cho từng user mới |
| `PUT` | `/users/me` | `UpdateMeCommandHandler` | Tự cập nhật hồ sơ cá nhân & múi giờ (+ `UserTimezoneUpdatedEvent`) |
| `POST` | `/users/me/avatar` | `UpdateAvatarCommandHandler` | Cập nhật ảnh đại diện cá nhân |
| `PUT` | `/users/{user_id}` | `UpdateUserCommandHandler` | Quản trị viên cập nhật hồ sơ người dùng |
| `DELETE` | `/users/{user_id}` | `DeactivateUserCommandHandler` | Vô hiệu hóa người dùng (+ `UserDeactivatedEvent`) |

### B. `rbac` (`/api/v1/rbac`)
| Method | Path | Handler (CQRS) | Mô tả |
|---|---|---|---|
| `GET` | `/rbac/roles` | `ListRolesQueryHandler` | Danh sách vai trò kèm quyền |
| `GET` | `/rbac/roles/{role_id}` | `GetRoleByIdQueryHandler` | Chi tiết vai trò |
| `POST` | `/rbac/roles` | `CreateRoleCommandHandler` | Tạo vai trò mới |
| `PUT` | `/rbac/roles/{role_id}` | `UpdateRoleCommandHandler` | Cập nhật vai trò |
| `DELETE` | `/rbac/roles/{role_id}` | `DeleteRoleCommandHandler` | Xóa vai trò |
| `GET` | `/rbac/permissions` | `ListPermissionsQueryHandler` | Danh sách quyền hạn |
| `POST` | `/rbac/permissions` | `CreatePermissionCommandHandler` | Tạo quyền hạn |
| `PUT` | `/rbac/permissions/{permission_id}` | `UpdatePermissionCommandHandler` | Cập nhật quyền hạn |
| `DELETE` | `/rbac/permissions/{permission_id}` | `DeletePermissionCommandHandler` | Xóa quyền hạn |
| `POST` | `/rbac/roles/{role_id}/permissions/{permission_id}` | `AssignPermissionToRoleCommandHandler` | Gán quyền vào vai trò |
| `DELETE` | `/rbac/roles/{role_id}/permissions/{permission_id}` | `RemovePermissionFromRoleCommandHandler` | Gỡ quyền khỏi vai trò |
| `GET` | `/rbac/users/{user_id}/roles` | `GetUserRolesQueryHandler` | Xem danh sách vai trò & quyền của người dùng |
| `PUT` | `/rbac/users/{user_id}/roles` | `SetUserRolesCommandHandler` | Cập nhật danh sách vai trò cho người dùng |
| `POST` | `/rbac/roles/{role_id}/api-keys` | `CreateRoleApiKeyCommandHandler` | Tạo API Key mới (trả về raw key 1 lần duy nhất) |
| `GET` | `/rbac/roles/{role_id}/api-keys` | `ListRoleApiKeysQueryHandler` | Liệt kê API Key của vai trò |
| `DELETE` | `/rbac/api-keys/{api_key_id}` | `RevokeRoleApiKeyCommandHandler` | Thu hồi API Key |

### C. `team` (`/api/v1/teams`)
| Method | Path | Handler (CQRS) | Mô tả |
|---|---|---|---|
| `GET` | `/teams` | `ListTeamsQueryHandler` | Danh sách nhóm phân trang kèm thông tin thành viên (qua `UserQueryPort`) |
| `GET` | `/teams/options` | `ListTeamOptionsQueryHandler` | Danh sách rút gọn `(id, team_name)` |
| `GET` | `/teams/{team_id}` | `GetTeamByIdQueryHandler` | Chi tiết nhóm kèm thông tin thành viên |
| `POST` | `/teams` | `CreateTeamCommandHandler` | Tạo nhóm mới (xác thực `member_ids` tồn tại qua `UserQueryPort`) |
| `PUT` | `/teams/{team_id}` | `UpdateTeamCommandHandler` | Cập nhật tên nhóm & danh sách thành viên |
| `DELETE` | `/teams/{team_id}` | `DeleteTeamCommandHandler` | Xóa nhóm |

### D. `auth` (`/api/v1/auth`)
| Method | Path | Handler (CQRS) | Mô tả |
|---|---|---|---|
| `POST` | `/auth/login` | `AuthenticateCommandHandler` | Đăng nhập email/mật khẩu, đặt cookie & trả cặp token |
| `POST` | `/auth/zalo-phone-login` | `AuthenticateZaloPhoneCommandHandler` | Đăng nhập bằng Zalo Phone Token (`httpx` async + `UserQueryPort`) |
| `POST` | `/auth/refresh` | `RefreshTokenCommandHandler` | Làm mới Access Token từ Refresh Token |
| `GET` | `/auth/me` | `GetMeQueryHandler` | Trả về hồ sơ bản thân + vai trò + tập quyền (`UserQueryPort` + `RbacQueryPort`) |
| `POST` | `/auth/change-password` | `ChangePasswordCommandHandler` | Đổi mật khẩu tài khoản hiện tại |
| `POST` | `/auth/forgot-password` | `ForgotPasswordCommandHandler` | Đặt lại mật khẩu mới + ghi `PasswordResetRequestedEvent` vào Outbox |
| `POST` | `/auth/logout` | Controller | Xóa auth cookies |

---

## 3. Outbox Worker Event Subscriptions (`app/worker/main.py`)

| Event Type (`outbox_events.event_type`) | Handler | Hành động |
|---|---|---|
| `UserRegisteredEvent` | `handle_user_registered` | 1. `RbacAssignmentPort.assign_default_role(user_id)`<br>2. `CreateAccountCommandHandler` (lũy đẳng: bỏ qua nếu đã tồn tại account; nếu mới thì ghi `AccountCreatedEvent` vào Outbox) |
| `AccountCreatedEvent` | `handle_account_created` | Gửi email chào mừng kèm mật khẩu tạm qua `AsyncNotificationDispatcher` / `EmailService` |
| `PasswordResetRequestedEvent` | `handle_password_reset_requested` | Lấy thông tin liên hệ qua `UserQueryPort.get_contact(user_id)` và gửi thông báo qua `AsyncNotificationDispatcher` |
