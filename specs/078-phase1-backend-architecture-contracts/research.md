# Nghiên cứu kỹ thuật: Pha 1 — Chốt Thiết Kế Đích Toàn Cục, Hợp Đồng Ranh Giới 16 Modules & Schema Thế Hệ Mới

**Feature**: `078-phase1-backend-architecture-contracts` | **Date**: 2026-12-16

Tài liệu này ghi lại các kết quả phân tích AST mã nguồn thực tế của `backend/app/` và các quyết định kỹ thuật để khóa cứng "bản vẽ thi công" ở Pha 1 cho đợt đại tu thác nước 7 Pha.

---

## 1. Giải phẫu Phụ thuộc Chéo Hiện tại (AST Audit) & Thiết kế DAG 10 Bậc (0 Vòng lặp)

- **Decision**: Sắp xếp toàn bộ 16 modules thành một đồ thị có hướng không chu trình (DAG) gồm 10 bậc tô-pô nghiêm ngặt (`rank(caller) > rank(callee)`), trong đó mỗi module chỉ được phép import `app.<callee>.contracts` của module có bậc thấp hơn:
  1. Bậc 1: `user`
  2. Bậc 2: `rbac`, `team`
  3. Bậc 3: `auth`
  4. Bậc 4: `meeting`, `homework`
  5. Bậc 5: `duty`
  6. Bậc 6: `permission_request`
  7. Bậc 7: `violation`, `bonus_point`
  8. Bậc 8: `zalo`, `billing`, `expense`
  9. Bậc 9: `reminder`, `report`
  10. Bậc 10: `chatbot`
- **Rationale (Giải quyết triệt để 5 vòng lặp phát hiện từ AST)**:
  1. *Vòng lặp `user <-> auth / meeting / violation / bonus_point / team / rbac`*: Phát hiện `UserModel` chỉ import các ORM model khác để khai báo `relationship(..., back_populates=...)`. **Quyết định**: Cấm ORM `relationship()` xuyên ranh giới module (vẫn giữ `ForeignKey("users.id")` ở mức PostgreSQL để toàn vẹn dữ liệu). `user` lập tức trở thành module đáy thuần khiết (0 phụ thuộc).
  2. *Vòng lặp `meeting <-> permission_request`*: Trước đây `meeting` phải gọi `PermissionRequestRepository` để biết ai xin vắng (`ABSENCE`) khi tính ghế trống và biết ai xin trễ (`LATE`) tới mấy giờ khi chốt điểm danh 23:59. **Quyết định**: Lưu trực tiếp `has_excused_absence: bool` và `excused_late_until: datetime | None` ngay trên `meeting_participants` (kèm `version: int` trên `meetings`). Khi đơn được duyệt/hủy, `permission_request` (Bậc 6) gọi xuống `meeting/contracts.py` (`MeetingEnrollmentPort`, Bậc 4). Chiều ngược từ `meeting` lên `permission_request` biến mất 100%.
  3. *Vòng lặp `meeting <-> duty`*: Trước đây `update_meeting_use_case` gọi trực tiếp `DutyRepository`. **Quyết định**: `meeting` (Bậc 4) chỉ phát sự kiện `MeetingScheduleUpdated` / `TraineeEnrolledInMeeting` trong `meeting/contracts.py`; `duty` (Bậc 5) lắng nghe qua Outbox để cập nhật lịch trực nhật và gửi nhắc nhở.
  4. *Phụ thuộc ngược `meeting / homework / duty -> violation`*: Phát hiện `homework` và `meeting` chỉ import hằng số `DEFAULT_VIOLATION_CHECK_DELAY_DAYS` từ `violation`, còn `meeting` (hạn đánh giá 24h) và `duty` (quá hạn trực nhật) gọi thẳng sang `violation` để phạt. **Quyết định**: Đưa cấu hình hệ thống `VIOLATION_CHECK_DELAY_DAYS` về `app.core.config.settings`; `meeting` phát `MeetingEvaluationOverdueDetected` và `duty` phát `DutyOverdueDetected` để `violation` (Bậc 7) tự lắng nghe và ghi Sổ cái Vi phạm.
  5. *Phụ thuộc ngược `auth -> zalo`*: Tách việc gửi thông báo tài khoản mới/quên mật khẩu thành sự kiện `AccountCreated` / `PasswordResetRequested` trong `auth/contracts.py` để tầng thông báo (`reminder` / `zalo` ở Bậc 8–9) tiêu thụ.
- **Alternatives considered**:
  - Đặt tất cả DTO/Event vào một thư mục chung `app/shared/contracts/`: **Loại bỏ** vì tạo ra một "Shared Monolith" nơi mọi thay đổi nhỏ đều chạm chung 1 thư mục trung tâm, làm mất quyền sở hữu hợp đồng của từng domain module.

---

## 2. Công cụ Khóa Ranh giới Tự động: `tach.toml` + AST Architecture Fitness Suite

- **Decision**: Khai báo cấu hình ranh giới chuẩn tại `backend/tach.toml` (khai báo rõ 16 modules, `depends_on` theo đúng DAG 10 bậc và `interfaces = ["contracts.py"]`) kết hợp bộ kiểm thử kiến trúc tự hành `backend/tests/architecture/test_architecture_fitness.py` sử dụng thư viện chuẩn Python 3.12 (`tomllib` + `ast`).
- **Rationale**:
  - Chạy tức thời (< 0.1 giây) trong `pytest` mà không phụ thuộc kết nối mạng hay binary ngoài.
  - Kiểm chứng toán học bằng thuật toán sắp xếp tô-pô rằng `tach.toml` không có chu trình, kiểm chứng toàn bộ 16 tệp `app/<module>/contracts.py` không import `fastapi`, `sqlalchemy`, hay `.infrastructure.`, và hỗ trợ danh sách `enforced_modules` để khóa cứng ngay các tệp Pha 1 và siết dần từng module từ Pha 2 đến Pha 6.
- **Alternatives considered**:
  - Chỉ ghi quy tắc trong `constitution.md`: **Loại bỏ** vì không thể tự động chặn lỗi import khi nhiều phiên coding diễn ra.

---

## 3. Thiết kế Chuỗi 4 Alembic Migrations Nguyên tử (Từ Head `049_reconcile_legacy_attendance`)

- **Decision**: Thiết kế 4 bản Alembic migrations tuần tự (mỗi revision ID dài 24–28 ký tự, tuân thủ nghiêm ngặt giới hạn `<= 32` ký tự của `alembic_version.version_num`):
  1. `050_create_outbox_events`: Tạo bảng `outbox_events` với composite partial index tối ưu cho worker polling (`status IN ('PENDING', 'RETRY')`, `available_at`).
  2. `051_meeting_self_roster_v2`: Thêm `meetings.version` (`INTEGER NOT NULL DEFAULT 1`), thêm `meeting_participants.has_excused_absence` (`BOOLEAN NOT NULL DEFAULT FALSE`) và `meeting_participants.excused_late_until` (`TIMESTAMPTZ NULL`); chạy SQL backfill trực tiếp từ các đơn `ABSENCE` và `LATE` đang hiệu lực (`is_deleted = FALSE`) trong `permission_requests`.
  3. `052_permission_state_machine`: Thêm các cột máy trạng thái trên `permission_requests`: `status` (`VARCHAR(30)`), `decided_by`, `decided_at`, `decision_note`, `cancelled_by`, `cancelled_at`, `cancel_reason`; backfill `is_deleted = FALSE -> status = 'APPROVED'` (`decided_at = created_at`), `is_deleted = TRUE -> status = 'CANCELLED'` (`cancelled_at = updated_at`, `cancelled_by = updated_by`); xóa phụ thuộc nghiệp vụ vào `is_deleted`.
  4. `053_violation_bonus_ledgers`:
     - Trên `bonus_points`: Xóa cứng (`DELETE`) toàn bộ các dòng lịch sử có `is_deleted = TRUE`; thêm các cột sổ cái `entry_type` (`'AWARD' | 'REVERSAL'`), `reference_entry_id` (self-FK), `source_type`, `source_id`; đảm bảo `date` là `TIMESTAMPTZ` chuẩn UTC; backfill dòng còn lại thành `entry_type = 'AWARD'` (`points > 0`); xóa cột `is_deleted`.
     - Trên `violations`: Xóa cứng (`DELETE`) các dòng `is_deleted = TRUE` **KHÔNG** nằm trong `invoice_items.reference_id` (`WHERE item_type = 'VIOLATION'` hoặc `reference_id IS NOT NULL`); thêm các cột sổ cái `entry_type` (`'CHARGE' | 'WAIVER'`), `weight_delta` (`+1` cho `CHARGE`, `-1` cho `WAIVER`), `reference_entry_id` (self-FK), `source_type`, `source_id`; backfill toàn bộ dòng còn lại thành `entry_type = 'CHARGE', weight_delta = 1`; với các dòng vốn có `is_deleted = TRUE` nhưng được giữ lại do dính `invoice_items`, tự động `INSERT` thêm 1 dòng đối ứng `entry_type = 'WAIVER', weight_delta = -1, reference_entry_id = original.id, date = original.updated_at`; cuối cùng xóa cột `is_deleted`.
- **Rationale**:
  - Chia thành 4 bước nhỏ giúp dễ kiểm chứng số liệu đối soát từng bảng và viết `downgrade()` chính xác 100%.
  - Bảo toàn tuyệt đối khóa tham chiếu `invoice_items.reference_id` và giữ khớp 100% tổng điểm thưởng, tổng lỗi vi phạm hiệu lực, số ghế trống buổi sinh hoạt trước và sau nâng cấp.
- **Alternatives considered**:
  - Gom tất cả thay đổi DDL và backfill của 5 bảng vào 1 file migration khổng lồ duy nhất: **Loại bỏ** vì khó cô lập lỗi khi test `downgrade()` và khó review từng miền dữ liệu.

---

## 4. Từ điển Lỗi Nghiệp vụ Chuẩn (`DomainError`) & Quy ước REST API v2

- **Decision**:
  - Xây dựng cây phân cấp `DomainError` thuần Python tại `backend/app/shared/domain/exceptions.py` (0 phụ thuộc FastAPI/Starlette) với mã lỗi ngữ nghĩa (`error_code: str`), thông điệp (`message: str`) và metadata cấu trúc (`details: dict[str, str | int | bool | None]`).
  - Làm sạch `backend/app/core/principal.py`: biến `AuthPrincipal` thành Value Object bất biến (`frozen=True`) và ném `ForbiddenError` thay vì `BadRequestException` + `fastapi.status`.
  - Chốt quy ước REST API v2 cho toàn bộ hành động thay đổi trạng thái nghiệp vụ (thay `DELETE` mang ngữ nghĩa hủy/gỡ phạt bằng các command endpoints tường minh: `POST /api/v2/permissions/{id}/cancel`, `POST /api/v2/permissions/{id}/approve`, `POST /api/v2/permissions/{id}/reject`, `POST /api/v2/violations/{id}/waive`, `POST /api/v2/bonus-points/{id}/reverse`).
- **Rationale**:
  - Đảm bảo Pha 2 chỉ việc gắn 1 Global Exception Handler ở `main.py` và Pha 3–6 không còn một dòng `from fastapi import HTTPException` nào trong tầng Domain hay Application.
  - Phản ánh trung thực bản chất State Machine và Append-Only Ledger ra hợp đồng REST v2.
- **Alternatives considered**:
  - Tiếp tục dùng HTTP `DELETE /violations/{id}` để tạo bút toán `WAIVER`: **Loại bỏ** vì HTTP `DELETE` không chuẩn cho việc truyền payload bắt buộc `{"reason": "..."}` và gây hiểu nhầm ngữ nghĩa với xóa bản ghi.
