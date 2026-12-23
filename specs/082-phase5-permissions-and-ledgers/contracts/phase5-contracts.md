# Hợp đồng Giao diện & API v2 (Phase 1): PHA 5 (`permission_request`, `violation`, `bonus_point`)

**Feature**: `082-phase5-permissions-and-ledgers` | **Date**: 2026-12-18

---

## 1. Module Public Contracts (`contracts.py`)

### Mở rộng nhỏ ở `app/user/contracts.py` (Tier 1)
- Bổ sung `UserMonthlyStatsPort(Protocol)`:
  - `async def adjust_violation_count(self, user_id: int, year: int, month: int, delta: int) -> None: ...`
  - `async def adjust_bonus_points(self, user_id: int, year: int, month: int, delta: int) -> None: ...`

### `app/permission_request/contracts.py` (Tier 6 — Giữ nguyên hợp đồng Pha 1)
- **`PermissionQueryPort`**: `get_request_summary`, `list_requests_for_period`.
- **Events**: `PermissionRequestSubmittedEvent`, `PermissionRequestApprovedEvent`, `PermissionRequestRejectedEvent`, `PermissionRequestCancelledEvent`.

### `app/violation/contracts.py` (Tier 7 — Giữ nguyên hợp đồng Pha 1)
- **`ViolationQueryPort`**: `get_user_balance`, `list_unbilled_active_charges`, `list_entries_for_actor`.
- **Events**: `ViolationChargedEvent`, `ViolationWaivedEvent`.

### `app/bonus_point/contracts.py` (Tier 7 — Giữ nguyên hợp đồng Pha 1)
- **`BonusPointQueryPort`**: `get_user_net_points`, `list_entries_for_actor`.
- **Events**: `BonusPointAwardedEvent`, `BonusPointReversedEvent`.

---

## 2. REST API v2 Endpoints (Gắn trên `app/main.py` với prefix `/api/v1`)

### A. `permission_request` (`/api/v1/permissions`)
| Method | Path | Handler (CQRS) | Mô tả |
|---|---|---|---|
| `GET` | `/permissions` | `ListPermissionRequestsQueryHandler` | Danh sách đơn phân trang, lọc theo `status`, `category`, `user_id`, tháng/năm |
| `GET` | `/permissions/{request_id}` | `GetPermissionRequestDetailQueryHandler` | Chi tiết đơn |
| `POST` | `/permissions` | `SubmitPermissionRequestCommandHandler` | Gửi đơn mới (áp dụng `AutoApprovalPolicy` / `ManualApprovalPolicy` + gọi Facade Pha 4) |
| `POST` | `/permissions/{request_id}/approve` | `ApprovePermissionRequestCommandHandler` | Quản trị viên duyệt đơn `SUBMITTED` $\rightarrow$ `APPROVED` |
| `POST` | `/permissions/{request_id}/reject` | `RejectPermissionRequestCommandHandler` | Quản trị viên từ chối đơn `SUBMITTED` $\rightarrow$ `REJECTED` |
| `POST` | `/permissions/{request_id}/cancel` | `CancelPermissionRequestCommandHandler` | Hủy đơn `SUBMITTED`/`APPROVED` $\rightarrow$ `CANCELLED` (+ hoàn tác Facade Pha 4) |

### B. `violation` (`/api/v1/violations`)
| Method | Path | Handler (CQRS) | Mô tả |
|---|---|---|---|
| `GET` | `/violations` | `ListViolationsQueryHandler` | Danh sách bút toán sổ cái phân trang, lọc theo `user_id`, `entry_type`, tháng/năm |
| `GET` | `/violations/balance/{user_id}` | `GetUserViolationBalanceQueryHandler` | Số dư vi phạm (`total_charges`, `total_waivers`, `active_violation_count`) |
| `POST` | `/violations` | `CreateViolationChargeCommandHandler` | Tạo bút toán `CHARGE (+1)` thủ công cho danh sách user + cập nhật `monthly_stats` |
| `POST` | `/violations/{entry_id}/waive` | `WaiveViolationCommandHandler` | Ghi bút toán đối ứng `WAIVER (-1)` cho 1 `CHARGE` + cập nhật `monthly_stats` |
| `POST` | `/violations/bulk-waive` | `BulkWaiveViolationsCommandHandler` | Gỡ phạt hàng loạt bằng bút toán `WAIVER (-1)` |

### C. `bonus_point` (`/api/v1/bonus-points`)
| Method | Path | Handler (CQRS) | Mô tả |
|---|---|---|---|
| `GET` | `/bonus-points` | `ListBonusPointsQueryHandler` | Danh sách bút toán sổ cái điểm thưởng phân trang |
| `GET` | `/bonus-points/balance/{user_id}` | `GetUserBonusBalanceQueryHandler` | Tổng điểm ròng (`net_points`) theo kỳ |
| `POST` | `/bonus-points` | `AwardBonusPointsCommandHandler` | Ghi bút toán `AWARD (+points)` + cập nhật `monthly_stats` |
| `POST` | `/bonus-points/{entry_id}/reverse` | `ReverseBonusPointCommandHandler` | Ghi bút toán đối ứng `REVERSAL (-points)` + cập nhật `monthly_stats` |
| `POST` | `/bonus-points/calculate-activity` | `CalculateActivityPointsCommandHandler` | Tính và cộng điểm hoạt động định kỳ bằng bút toán `AWARD` |

---

## 3. Outbox Worker Consumers (`app/worker/main.py`)

| Event Type | Handler | Hành động |
|---|---|---|
| `meeting.unexcused_absence_detected.v1`<br>`meeting.unexcused_late_detected.v1`<br>`meeting.evaluation_overdue.v1`<br>`homework.overdue_detected.v1`<br>`duty.overdue_detected.v1` | `OnViolationSourceDetectedHandler` | Kiểm tra lũy đẳng `(user_id, source_type, source_id)` và đơn miễn trừ hợp lệ $\rightarrow$ ghi `CHARGE (+1)` + cập nhật `monthly_stats` |
| `permission_request.approved.v1`<br>`permission_request.rejected.v1`<br>`permission_request.cancelled.v1` | `OnPermissionStatusNotificationHandler` | Gửi thông báo trạng thái đơn qua `AsyncNotificationDispatcher` |
| `violation.charged.v1`<br>`violation.waived.v1` | `OnViolationNotificationHandler` | Gửi thông báo biến động vi phạm qua `AsyncNotificationDispatcher` |
| `bonus_point.awarded.v1`<br>`bonus_point.reversed.v1` | `OnBonusPointNotificationHandler` | Gửi thông báo biến động điểm thưởng qua `AsyncNotificationDispatcher` |
