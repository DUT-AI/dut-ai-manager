# Mô Hình Dữ Liệu Đích & Quy Tắc Backfill (Pha 1)

**Feature**: `078-phase1-backend-architecture-contracts` | **Date**: 2026-12-16
**Alembic Base Head**: `049_reconcile_legacy_attendance`

> **Quy tắc bắt buộc**: Mọi `revision` ID của Alembic tuyệt đối `<= 32` ký tự. Mọi cột thời gian sử dụng `DateTime(timezone=True)` (`TIMESTAMPTZ` chuẩn UTC).

---

## 1. Bảng Mới: `outbox_events` (Migration `050_create_outbox_events`)

Lưu trữ nguyên tử các sự kiện nghiệp vụ/tích hợp phát sinh trong `AsyncUnitOfWork` để Dedicated Worker phát tán tin cậy (At-Least-Once Delivery).

| Cột | Kiểu PostgreSQL | Ràng buộc | Mô tả |
|-----|-----------------|-----------|-------|
| `id` | `UUID` | `PRIMARY KEY` | UUIDv7 sinh theo thời gian tạo để tối ưu B-Tree locality |
| `event_type` | `VARCHAR(150)` | `NOT NULL` | Định danh sự kiện chuẩn (ví dụ: `meeting.trainee_enrolled.v1`) |
| `aggregate_type` | `VARCHAR(80)` | `NOT NULL` | Tên Aggregate nguồn (`meeting`, `permission_request`, `violation`,...) |
| `aggregate_id` | `VARCHAR(64)` | `NOT NULL` | ID thực thể nguồn (chuỗi hóa hỗ trợ cả `int` và `UUID`) |
| `payload` | `JSONB` | `NOT NULL` | Dữ liệu sự kiện đã chuẩn hóa kiểu tĩnh từ Pydantic Value Object |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'PENDING'` | `'PENDING'`, `'PROCESSING'`, `'COMPLETED'`, `'DEAD_LETTER'` |
| `retry_count` | `INTEGER` | `NOT NULL DEFAULT 0` | Số lần đã thử gửi thất bại |
| `max_retries` | `INTEGER` | `NOT NULL DEFAULT 5` | Ngưỡng tối đa trước khi chuyển sang `'DEAD_LETTER'` |
| `available_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Thời điểm cho phép worker nhặt xử lý (phục vụ exponential backoff & delayed events) |
| `processed_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm hoàn tất thành công |
| `last_error` | `TEXT` | `NULL` | Thông báo lỗi của lần thử gần nhất |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Thời điểm ghi vào Outbox cùng giao dịch chính |

### Indexes trên `outbox_events`
- `ix_outbox_events_poll`: `(available_at ASC, created_at ASC) WHERE status = 'PENDING'` (Partial Index siêu nhẹ giúp Worker `SELECT ... FOR UPDATE SKIP LOCKED` trong < 1ms).
- `ix_outbox_events_aggregate`: `(aggregate_type, aggregate_id)`.
- `ix_outbox_events_dead_letter`: `(created_at DESC) WHERE status = 'DEAD_LETTER'`.

---

## 2. Nâng Cấp Tự Chủ Buổi Sinh Hoạt: `meetings` & `meeting_participants` (Migration `051_meeting_self_roster_v2`)

Giúp phân hệ `meeting` tự chủ 100% việc tính ghế trống, kiểm tra đi trễ có phép khi quẹt thẻ ESP32/QR và chốt chuyên cần lúc 23:59 mà không cần truy vấn `permission_requests`.

### 2.1. Bảng `meetings` (Bổ sung cột)

| Cột mới | Kiểu PostgreSQL | Ràng buộc | Mô tả |
|---------|-----------------|-----------|-------|
| `version` | `INTEGER` | `NOT NULL DEFAULT 1` | Bộ đếm phiên bản Optimistic Concurrency Control (`version = version + 1` mỗi lần thay đổi sĩ số/lịch) |

### 2.2. Bảng `meeting_participants` (Bổ sung cột)

| Cột mới | Kiểu PostgreSQL | Ràng buộc | Mô tả |
|---------|-----------------|-----------|-------|
| `has_excused_absence` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | `TRUE` khi thành viên có đơn xin vắng (`ABSENCE`) đã được duyệt — nhả 1 ghế cho buổi họp |
| `excused_late_until` | `TIMESTAMPTZ` | `NULL` | Mốc giờ dự kiến đến đã được duyệt qua đơn xin đi trễ (`LATE`) |

- **Index bổ sung**: `ix_meeting_participants_seat_calc` trên `(meeting_id, has_excused_absence)` hỗ trợ đếm nhanh số ghế đang bị chiếm.
- **Công thức ghế trống tự chủ trên `Meeting`**:
  `available_seats = max(0, max_seats - count(p for p in participants if not p.has_excused_absence and p.punctuality_status != 'ABSENT_EXCUSED'))`

### 2.3. Quy tắc Zero-Loss Backfill (`051`)
1. Đồng bộ `has_excused_absence = TRUE` cho mọi dòng `meeting_participants` thỏa mãn một trong hai điều kiện:
   - Hiện đã có `punctuality_status = 'ABSENT_EXCUSED'`, **HOẶC**
   - Tồn tại bản ghi `permission_requests` với `is_deleted = FALSE`, `category = 'ABSENCE'`, `created_by = meeting_participants.user_id` và `(payload ->> 'meeting_id')::integer = meeting_participants.meeting_id`.
2. Đồng bộ `excused_late_until` cho mọi dòng `meeting_participants` từ bản ghi `permission_requests` mới nhất có `is_deleted = FALSE`, `category = 'LATE'`, `created_by = meeting_participants.user_id` và `(payload ->> 'meeting_id')::integer = meeting_participants.meeting_id` (parse `(payload ->> 'start_time')::timestamptz`).

---

## 3. Nâng Cấp Máy Trạng Thái Đơn Xin Phép: `permission_requests` (Migration `052_permission_state_machine`)

Chuyển từ mô hình không có trạng thái (dùng `is_deleted` để hủy đơn) sang State Machine có kiểm toán đầy đủ.

### 3.1. Các cột bổ sung & thay đổi trên `permission_requests`

| Cột | Kiểu PostgreSQL | Ràng buộc | Mô tả |
|-----|-----------------|-----------|-------|
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'SUBMITTED'` | `'SUBMITTED'`, `'APPROVED'`, `'REJECTED'`, `'CANCELLED'` |
| `decided_by` | `INTEGER` | `NULL`, `FK -> users.id` | Người duyệt/từ chối (`NULL` nếu hệ thống `AutoApprovalPolicy` tự động duyệt) |
| `decided_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm đơn được chốt `APPROVED` hoặc `REJECTED` |
| `decision_note` | `VARCHAR(500)` | `NULL` | Ghi chú phê duyệt hoặc lý do từ chối |
| `cancelled_by` | `INTEGER` | `NULL`, `FK -> users.id` | Người thực hiện hủy đơn |
| `cancelled_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm hủy đơn |
| `cancel_reason` | `VARCHAR(500)` | `NULL` | Lý do hủy đơn |

- **Loại bỏ cột cũ**: Sau khi backfill sang `status`, xóa cột `is_deleted` trên `permission_requests` (khi `downgrade()` sẽ tái tạo `is_deleted` từ `status == 'CANCELLED'`).
- **Indexes bổ sung**: `ix_permission_requests_status_category` trên `(status, category, created_at DESC)`.

### 3.2. Sơ đồ Chuyển Trạng Thái (`PermissionStatus`)
- `SUBMITTED` $\rightarrow$ `APPROVED` (bởi `AutoApprovalPolicy` ngay trong cùng UoW hoặc bởi Mentor/Admin duyệt tay).
- `SUBMITTED` $\rightarrow$ `REJECTED` (bởi Mentor/Admin từ chối).
- `SUBMITTED` | `APPROVED` $\rightarrow$ `CANCELLED` (khi học viên hoặc Admin thực hiện hành động Hủy đơn hợp lệ trước giờ bắt đầu).
- `REJECTED` và `CANCELLED` là trạng thái kết thúc (terminal states).

### 3.3. Quy tắc Zero-Loss Backfill (`052`)
- Mọi đơn lịch sử có `is_deleted = FALSE` $\rightarrow$ `status = 'APPROVED'`, `decided_at = created_at`, `decision_note = 'Auto-migrated active permission request'`.
- Mọi đơn lịch sử có `is_deleted = TRUE` $\rightarrow$ `status = 'CANCELLED'`, `cancelled_at = COALESCE(updated_at, created_at)`, `cancelled_by = updated_by`, `cancel_reason = 'Migrated from legacy soft-deleted state'`.

---

## 4. Hai Sổ Cái Bất Biến Độc Lập: `violations` & `bonus_points` (Migration `053_violation_bonus_ledgers`)

Giữ tách biệt 2 phân hệ `violation` và `bonus_point`, chuyển từng bảng thành Sổ cái Bất biến (Append-Only Ledger) và dọn sạch các dòng `is_deleted = TRUE` cũ theo đúng Option B đã chốt.

### 4.1. Sổ cái Vi phạm (`violations`)

| Cột | Kiểu PostgreSQL | Ràng buộc | Mô tả |
|-----|-----------------|-----------|-------|
| `id` | `INTEGER` | `PRIMARY KEY` | Giữ nguyên ID lịch sử để bảo toàn `invoice_items.reference_id` |
| `user_id` | `INTEGER` | `NOT NULL`, `FK -> users.id` | Thành viên bị ghi nhận / được miễn trừ |
| `entry_type` | `VARCHAR(20)` | `NOT NULL DEFAULT 'CHARGE'` | `'CHARGE'` (Ghi phạt) hoặc `'WAIVER'` (Miễn phạt đối ứng) |
| `weight_delta` | `INTEGER` | `NOT NULL DEFAULT 1` | `+1` nếu `entry_type = 'CHARGE'`, `-1` nếu `entry_type = 'WAIVER'` (CHECK constraint) |
| `reference_entry_id` | `INTEGER` | `NULL`, `FK -> violations.id` | Bắt buộc có khi `entry_type = 'WAIVER'` (trỏ về bút toán `CHARGE` gốc); Unique partial index đảm bảo 1 lỗi gốc chỉ được miễn trừ tối đa 1 lần |
| `source_type` | `VARCHAR(40)` | `NOT NULL DEFAULT 'MANUAL'` | `'MANUAL'`, `'MEETING_ABSENCE'`, `'MEETING_LATE'`, `'MEETING_EVAL'`, `'HOMEWORK_OVERDUE'`, `'DUTY_OVERDUE'`, `'PERMISSION_WAIVER'` |
| `source_id` | `VARCHAR(64)` | `NULL` | ID sự kiện/thực thể nguồn gây phạt hoặc đơn phép gây miễn phạt |
| `reason` | `VARCHAR(500)` | `NOT NULL` | Lý do ghi phạt hoặc lý do miễn phạt |
| `date` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm hiệu lực nghiệp vụ của bút toán (UTC) |
| `created_by`, `created_at` | Audit chuẩn | | Bất biến sau khi tạo (xóa cột `is_deleted`) |

- **Ràng buộc chống miễn phạt trùng**: `uq_violations_waiver_per_charge` — `UNIQUE (reference_entry_id) WHERE entry_type = 'WAIVER'`.
- **CHECK Constraint**: `(entry_type = 'CHARGE' AND weight_delta = 1 AND reference_entry_id IS NULL) OR (entry_type = 'WAIVER' AND weight_delta = -1 AND reference_entry_id IS NOT NULL)`.
- **Tính tổng lỗi hiệu lực của User**: `SUM(weight_delta)` theo `user_id` (và khoảng `date`).

#### Quy tắc Dọn dẹp & Zero-Loss Backfill cho `violations` (Option B):
1. Xóa cứng (`DELETE FROM violations`) toàn bộ dòng có `is_deleted = TRUE` **VÀ** `id NOT IN (SELECT DISTINCT reference_id FROM invoice_items WHERE reference_id IS NOT NULL)`.
2. Thêm các cột sổ cái mới (`entry_type`, `weight_delta`, `reference_entry_id`, `source_type`, `source_id`).
3. Toàn bộ các dòng đang có mặt trong bảng được gán `entry_type = 'CHARGE'`, `weight_delta = 1`, `source_type = 'LEGACY_IMPORT'`.
4. Với riêng các dòng còn lại mà vẫn có `is_deleted = TRUE` (tức các dòng từng bị xóa mềm nhưng đang dính tham chiếu từ `invoice_items`), thực hiện `INSERT INTO violations` sinh tự động 1 dòng đối ứng cho mỗi dòng đó:
   - `user_id = orig.user_id`, `entry_type = 'WAIVER'`, `weight_delta = -1`, `reference_entry_id = orig.id`, `source_type = 'LEGACY_WAIVER'`, `reason = 'Auto-waived legacy soft-deleted violation referenced by invoice'`, `date = COALESCE(orig.updated_at, orig.date)`, `created_by = orig.updated_by`, `created_at = COALESCE(orig.updated_at, NOW())`.
5. Xóa cột `is_deleted` và kích hoạt `CHECK` constraint + Unique partial index.

### 4.2. Sổ cái Điểm thưởng (`bonus_points`)

| Cột | Kiểu PostgreSQL | Ràng buộc | Mô tả |
|-----|-----------------|-----------|-------|
| `id` | `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `user_id` | `INTEGER` | `NOT NULL`, `FK -> users.id` | Thành viên nhận điểm / bị thu hồi điểm |
| `entry_type` | `VARCHAR(20)` | `NOT NULL DEFAULT 'AWARD'` | `'AWARD'` (Cộng điểm / bút toán gốc) hoặc `'REVERSAL'` (Đảo ngược / thu hồi bút toán gốc) |
| `points` | `INTEGER` | `NOT NULL` | Số điểm có dấu của bút toán (khi `REVERSAL` có giá trị bằng `-orig.points` để tổng đại số bằng `0`) |
| `type` | `VARCHAR(50)` | `NOT NULL DEFAULT 'OTHER'` | Phân loại hoạt động (`BonusPointType`, backfill hết các giá trị `NULL` cũ bằng hàm suy diễn chuẩn) |
| `reference_entry_id` | `INTEGER` | `NULL`, `FK -> bonus_points.id` | Bắt buộc có khi `entry_type = 'REVERSAL'` (Unique partial index: mỗi bút toán `AWARD` chỉ được đảo ngược tối đa 1 lần) |
| `source_type` | `VARCHAR(40)` | `NOT NULL DEFAULT 'MANUAL'` | `'MANUAL'`, `'ACTIVITY_SCORING'`, `'HOMEWORK_BONUS'`, `'ADMIN_REVERSAL'` |
| `source_id` | `VARCHAR(64)` | `NULL` | ID nguồn phát sinh (nếu tự động) |
| `reason` | `VARCHAR(500)` | `NOT NULL` | Lý do cộng điểm hoặc lý do thu hồi |
| `date` | `TIMESTAMPTZ` | `NOT NULL` | Chuyển từ `TIMESTAMP` (naive cũ) sang `TIMESTAMPTZ` chuẩn UTC (`AT TIME ZONE 'UTC'`) |
| `created_by`, `created_at` | Audit chuẩn | | Bất biến sau khi tạo (xóa cột `is_deleted`) |

- **Ràng buộc chống thu hồi trùng**: `uq_bonus_points_reversal_per_award` — `UNIQUE (reference_entry_id) WHERE entry_type = 'REVERSAL'`.
- **Tính tổng điểm thưởng hiệu lực của User**: `COALESCE(SUM(points), 0)` theo `user_id` (và khoảng `date`).

#### Quy tắc Dọn dẹp & Zero-Loss Backfill cho `bonus_points` (Option B):
1. Xóa cứng (`DELETE FROM bonus_points WHERE is_deleted = TRUE`) toàn bộ các dòng đã xóa mềm trong quá khứ.
2. Chuẩn hóa cột `date` sang `TIMESTAMPTZ` và chuẩn hóa các dòng có `type IS NULL` sang giá trị phân loại hợp lệ (`'OTHER'` hoặc theo quy tắc từ khóa `reason`).
3. Thêm các cột sổ cái (`entry_type = 'AWARD'`, `reference_entry_id = NULL`, `source_type = 'LEGACY_IMPORT'`, `source_id = NULL`).
4. Xóa cột `is_deleted` và kích hoạt Unique partial index.
