# Nghiên cứu Kỹ thuật (Phase 0): PHA 3 — Tầng Đáy (`user`, `rbac`, `team`, `auth`)

**Feature**: `080-phase3-identity-rbac-team` | **Date**: 2026-12-16

## 1. Tách rời ORM Relationships xuyên Module (Zero Cross-Module ORM Import)

- **Decision**: Loại bỏ hoàn toàn mọi `import` ORM model chéo module và `relationship(...)` trỏ sang module khác khỏi `UserModel`, `RoleModel`, `TeamMemberModel`, và `AccountModel`. Di chuyển `UserRoleModel` (`user_roles`) từ `app/user/infrastructure/model.py` sang `app/rbac/infrastructure/model.py`.
- **Rationale**:
  - `UserModel` cũ import trực tiếp `AccountModel`, `RoleModel`, `TeamMemberModel`, `ViolationModel`, `BonusPointModel`, `MeetingParticipant`, vi phạm nghiêm trọng rào chắn `tach.toml` (`user` ở Tier 1 với `depends_on = []`).
  - `user_roles` là bảng phân quyền thuộc quyền sở hữu của `rbac` (Tier 2, `depends_on = ["user"]`). Trong SQLAlchemy, cột `user_id: Mapped[int] = mapped_column(Integer, index=True)` (hoặc FK đã do Alembic quản lý ở mức DB) không cần import `UserModel` hay khai báo `relationship("UserModel")`.
  - Khi `team` hoặc `auth` cần thông tin hiển thị của người dùng (`name`, `email`, `avatar_url`, `timezone`, `is_active`), chúng gọi qua `UserQueryPort` (`app.user.contracts`) thay vì JOIN ORM trực tiếp.
- **Alternatives considered**:
  - Giữ `relationship` dạng chuỗi (`relationship("UserModel")`): Bị loại bỏ vì gây phụ thuộc ẩn lúc SQLAlchemy cấu hình mapper và dễ phát sinh lỗi khi test độc lập từng module.

## 2. Tách biệt CQRS (Command Aggregate vs. Fast Async SQL Query Projection)

- **Decision**:
  - **Command side** (`application/commands/`): Mỗi thao tác ghi là 1 file / 1 `CommandHandler` dùng `AsyncUnitOfWork` tường minh (`async with self.uow:`), tải/lưu Aggregate qua Async Repository (`AsyncSession`), gọi `self.uow.track(...)` hoặc `self.uow.stage_event(...)`, `await self.uow.commit()`, và chỉ ném `DomainError`.
  - **Query side** (`application/queries/`): Mỗi truy vấn đọc là 1 file / 1 `QueryHandler` dùng `AsyncSession` chạy thẳng `sqlalchemy.select(...)` chiếu trực tiếp ra Pydantic V2 Read DTO (`ConfigDict(frozen=True)`), không gọi `to_entity()` và không đi qua Aggregate ghi.
  - **Public Contract Ports** (`infrastructure/query_port.py` hoặc `application/ports_impl.py`): Hiện thực hóa `UserQueryPort`, `RbacQueryPort`, `RbacAssignmentPort`, `TeamQueryPort`, `TokenVerifierPort` bằng Pure Async SQL, đăng ký vào Dishka `Provider` của từng module.
- **Rationale**: Loại bỏ N+1 query, loại bỏ việc nạp cả đồ thị Entity nặng chỉ để trả về list/option, đồng thời giúp các module tầng trên gọi `contracts.py` với độ trễ thấp nhất.
- **Alternatives considered**: Dùng chung Repository cho cả Command và Query — bị loại bỏ vì vi phạm nguyên tắc Pragmatic CQRS của bản thiết kế Greenfield.

## 3. Tầng Xác thực API Gateway (`app/core/deps.py`) không dùng `ContextVar`

- **Decision**: Viết lại hoàn toàn `app/core/deps.py` sang 100% Async sử dụng Dishka (`FromDishka[TokenVerifierPort]`, `FromDishka[RbacQueryPort]`), hỗ trợ cả:
  1. **JWT Access Token** (từ cookie `access_token` hoặc header `Authorization: Bearer <jwt>`), giải mã và kiểm tra trạng thái hoạt động qua `TokenVerifierPort.resolve_principal_from_token(...)`.
  2. **API Key** (từ header `X-API-Key` hoặc `Authorization: Bearer sk-...`), xác thực qua `RbacQueryPort.verify_api_key(...)`.
  3. Trả về đối tượng `AuthPrincipal` bất biến (`app/core/principal.py`), ném `AuthenticationRequiredError` (401) hoặc `ForbiddenError` (403) thay vì `BadRequestException` / `HTTPException`, và xóa bỏ hoàn toàn `set_current_user_id` (`ContextVar`).
- **Rationale**: `app/core/deps.py` cũ vẫn import `app.core.context`, `app.core.database` (đã xóa ở Pha 2) và `RoleRepository` đồng bộ. Viết lại qua Dishka + Contract Ports giúp `core/deps.py` sạch sẽ, bất đồng bộ hoàn toàn và tuân thủ DAG.
- **Alternatives considered**: Đưa xác thực vào FastAPI middleware — bị loại bỏ vì Dishka `FromDishka` trong FastAPI dependencies (`Depends` / `DishkaRoute`) tích hợp tự nhiên với `Scope.REQUEST` và OpenAPI security schemes.

## 4. Xác thực Zalo Phone trong `auth` mà không vi phạm DAG

- **Decision**: Giữ tính năng đăng nhập bằng Zalo Phone Token (`POST /auth/zalo-phone-login`) nhưng thay `requests.get` đồng bộ bằng `httpx.AsyncClient` bất đồng bộ (gọi thẳng `https://graph.zalo.me/v2.0/me/info` bằng cấu hình `settings.ZALO_APP_SECRET` / `settings.ZALO_OA_ACCESS_TOKEN`), và tra cứu người dùng qua `UserQueryPort.get_by_phone_numbers(...)` (bổ sung vào `app/user/contracts.py`).
- **Rationale**: Giữ đúng rào chắn DAG (`auth` Tier 3 chỉ phụ thuộc `user` và `rbac`, tuyệt đối không import `app.zalo` Tier 6) mà vẫn bảo toàn 100% chức năng đăng nhập Zalo Mini App.
- **Alternatives considered**: Bỏ hẳn Zalo Phone login — không cần thiết vì thay `requests` sang `httpx` rất gọn và an toàn.

## 5. Outbox Worker Consumers cho Pha 3 (`app/worker/main.py`)

- **Decision**:
  - Khi `user` tạo người dùng mới (`CreateUserCommand` hoặc `ImportUsersCommand`), `user` ghi `UserRegisteredEvent` vào Outbox trong cùng giao dịch `AsyncUnitOfWork`.
  - Đăng ký 3 Outbox event handlers trong `app/worker/main.py` (`build_registry()`):
    1. `UserRegisteredEvent` $\rightarrow$ `OnUserRegisteredHandler`: Gọi `RbacAssignmentPort.assign_default_role(user_id)` và `CreateAccountCommand` (lũy đẳng: nếu đã có account cho `user_id` thì bỏ qua, ngược lại tạo mật khẩu tạm và ghi `AccountCreatedEvent` vào Outbox).
    2. `AccountCreatedEvent` $\rightarrow$ `OnAccountCreatedNotificationHandler`: Gửi email chào mừng kèm mật khẩu tạm qua `AsyncNotificationDispatcher` / `EmailService` (`asyncio.to_thread` được chờ `await` đàng hoàng trong Worker, không `create_task` thả nổi).
    3. `PasswordResetRequestedEvent` $\rightarrow$ `OnPasswordResetNotificationHandler`: Tra cứu thông tin liên hệ qua `UserQueryPort.get_contact(user_id)` và gửi thông báo qua `AsyncNotificationDispatcher` (Email / Discord / Zalo nếu có cấu hình), không import trực tiếp `app.zalo`.
- **Rationale**: Đảm bảo tính nguyên tử, tự động retry với backoff và DLQ replay nếu dịch vụ gửi email/thông báo gặp sự cố, xóa bỏ hoàn toàn `AccountNotificationHandler` cũ import chéo `app.zalo`.
- **Alternatives considered**: Tạo account đồng bộ trong `user` module — vi phạm DAG (`user` không được biết `auth` và `rbac`).

## 6. Kích hoạt Hàng rào `tach.toml` và Kiểm định Pha 3

- **Decision**: Thêm `"app/user"`, `"app/rbac"`, `"app/team"`, `"app/auth"` vào danh sách `strict_enforced_paths` trong `backend/tach.toml`, đồng thời đăng ký `UserProvider`, `RbacProvider`, `TeamProvider`, `AuthProvider` vào Dishka container của cả `app/main.py` (Gateway) và `app/worker/main.py` (Worker), và gắn 4 router (`/api/v1/users`, `/api/v1/rbac`, `/api/v1/teams`, `/api/v1/auth`) vào `app/main.py`.
- **Rationale**: Khóa cứng ranh giới 4 module tầng đáy ngay khi hoàn thành Pha 3, đảm bảo các Pha 4–6 không thể vi phạm ngược xuống tầng đáy.
