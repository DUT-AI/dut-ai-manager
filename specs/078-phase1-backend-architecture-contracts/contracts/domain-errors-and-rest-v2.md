# Từ Điển Lỗi Nghiệp Vụ Chuẩn (`DomainError`) & Quy Ước Hợp Đồng REST API v2

**Feature**: `078-phase1-backend-architecture-contracts` | **Date**: 2026-12-16

---

## 1. Cây Phân Cấp `DomainError` (`backend/app/shared/domain/exceptions.py`)

Tầng Domain và Application từ Pha 2–6 **CẤM TUYỆT ĐỐI** sử dụng `fastapi.HTTPException` hoặc `BadRequestException` gắn HTTP status code. Mọi lỗi nghiệp vụ phải ném một trong các lớp con của `DomainError` thuần Python dưới đây:

| Lớp Exception | `error_code` mặc định | HTTP Status ánh xạ | Khi nào sử dụng |
|---------------|-----------------------|--------------------|-----------------|
| `DomainError` (Base) | `DOMAIN_ERROR` | `400 Bad Request` | Lớp cha trừu tượng của toàn bộ lỗi nghiệp vụ |
| `ValidationDomainError` | `VALIDATION_FAILED` | `400 Bad Request` | Dữ liệu đầu vào/tham số vi phạm bất biến của Value Object hoặc Aggregate (ví dụ: giờ kết thúc trước giờ bắt đầu, thiếu trường bắt buộc theo loại đơn) |
| `BusinessRuleViolationError` | `BUSINESS_RULE_VIOLATED` | `422 Unprocessable Entity` | Hành động không hợp lệ theo luật nghiệp vụ (ví dụ: buổi họp đã bắt đầu, thành viên đã điểm danh nên không thể hủy đơn, vượt quá số ngày cho phép hoãn bài tập) |
| `EntityNotFoundError` | `ENTITY_NOT_FOUND` | `404 Not Found` | Không tìm thấy thực thể theo ID (`Meeting`, `Homework`, `PermissionRequest`, `User`,...) |
| `ResourceConflictError` | `RESOURCE_CONFLICT` | `409 Conflict` | Đã tồn tại bản ghi trùng (ví dụ: thành viên đã có mặt trong buổi họp, đã có đơn đang chờ/đã duyệt, lỗi gốc đã được miễn phạt trước đó) |
| `CapacityExceededError` | `CAPACITY_EXCEEDED` | `409 Conflict` | Buổi sinh hoạt đã hết chỗ ngồi (`available_seats <= 0`) |
| `ConcurrencyConflictError` | `CONCURRENCY_CONFLICT` | `409 Conflict` | Lệch `version` Optimistic Locking khi 2 giao dịch cùng sửa 1 Aggregate |
| `AuthenticationRequiredError` | `AUTHENTICATION_REQUIRED` | `401 Unauthorized` | Thiếu thông tin đăng nhập, token hết hạn, hoặc tài khoản đã bị khóa (`!is_active`) |
| `ForbiddenError` | `FORBIDDEN` | `403 Forbidden` | `AuthPrincipal` không đủ quyền RBAC hoặc cố truy cập/thao tác trên dữ liệu của người khác |
| `InvalidStateTransitionError` | `INVALID_STATE_TRANSITION` | `409 Conflict` | Chuyển trạng thái không hợp lệ trên State Machine (ví dụ: duyệt một đơn đã bị `CANCELLED` hoặc `REJECTED`) |

### Hợp đồng thuộc tính của `DomainError`
```python
class DomainError(Exception):
    error_code: str
    message: str
    details: dict[str, str | int | float | bool | None]
```

---

## 2. Chuẩn Envelope Phản Hồi & Quy Tắc Che Dấu Log REST API v2

### 2.1. Envelope Phản Hồi Chuẩn (`ApiResponse[T]`)
```json
{
  "is_success": false,
  "error_code": "CAPACITY_EXCEEDED",
  "message": "Buổi sinh hoạt đã hết chỗ ngồi (0/30)",
  "data": null,
  "details": {
    "meeting_id": 42,
    "max_seats": 30,
    "available_seats": 0
  }
}
```
*(Khi thành công: `is_success: true`, `error_code: null`, `message: "..."`, `data: <T>`, `pagination: <PaginationMeta | null>`).*

### 2.2. Bộ Lọc Che Dấu Dữ Liệu Nhạy Cảm Khi Ghi Nhật Ký (`SensitivePayloadRedactor`)
- Định nghĩa tiện ích thuần tại `backend/app/shared/domain/redaction.py` (được Global Exception Handlers ở Pha 2 gọi trước khi log bất kỳ request body hay params nào):
- Mọi khóa khớp không phân biệt hoa thường với tập mẫu `{"password", "old_password", "new_password", "token", "access_token", "refresh_token", "reset_token", "secret", "api_key", "authorization"}` đều bị thay giá trị thành `"***REDACTED***"`.

---

## 3. Quy Hoạch Các Endpoint Hành Động Nghiệp Vụ Tường Minh (REST API v2)

Thay thế hoàn toàn việc lạm dụng `DELETE` / `PUT .../restore` mang ngữ nghĩa hủy đơn, gỡ phạt hay thu hồi điểm thưởng:

### 3.1. Phân hệ Đơn xin phép (`permission_request` — State Machine)
| Hành động nghiệp vụ | Endpoint v2 | Request Payload | Thay đổi trạng thái |
|---------------------|-------------|-----------------|---------------------|
| Gửi đơn mới | `POST /api/v1/permissions` *(chuẩn hóa v2)* | `{ "category": "...", "note": "...", ... }` | `-> SUBMITTED` (và `-> APPROVED` ngay nếu thỏa `AutoApprovalPolicy`) |
| Phê duyệt thủ công | `POST /api/v1/permissions/{id}/approve` | `{ "decision_note": "..." }` | `SUBMITTED -> APPROVED` |
| Từ chối đơn | `POST /api/v1/permissions/{id}/reject` | `{ "decision_note": "Lý do từ chối (bắt buộc)" }` | `SUBMITTED -> REJECTED` |
| Hủy đơn đã gửi/đã duyệt | `POST /api/v1/permissions/{id}/cancel` | `{ "cancel_reason": "Lý do hủy đơn (bắt buộc)" }` | `SUBMITTED \| APPROVED -> CANCELLED` (gọi Port hoàn tác ghế/deadline) |

*(Loại bỏ `DELETE /permissions/{id}` và `PUT /permissions/{id}/restore`).*

### 3.2. Phân hệ Sổ cái Vi phạm (`violation` — Append-Only Ledger)
| Hành động nghiệp vụ | Endpoint v2 | Request Payload | Tác động Sổ cái |
|---------------------|-------------|-----------------|-----------------|
| Ghi nhận lỗi phạt mới | `POST /api/v1/violations` | `{ "user_id": 12, "reason": "...", "date": "..." }` | Thêm bút toán `CHARGE` (`weight_delta = +1`) |
| Miễn trừ / Ân xá 1 lỗi | `POST /api/v1/violations/{id}/waive` | `{ "reason": "Lý do miễn phạt (bắt buộc)" }` | Thêm bút toán `WAIVER` (`weight_delta = -1`, `reference_entry_id = id`) |
| Xem sổ cái & số dư lỗi | `GET /api/v1/violations` | `?user_id=12&entry_type=...&month=...&year=...` | Trả danh sách bút toán kèm tổng số dư lỗi hiệu lực |

*(Loại bỏ `PUT /violations/{id}`, `DELETE /violations/{id}`, `POST /violations/bulk-delete`, `PUT /violations/{id}/restore`).*

### 3.3. Phân hệ Sổ cái Điểm thưởng (`bonus_point` — Append-Only Ledger)
| Hành động nghiệp vụ | Endpoint v2 | Request Payload | Tác động Sổ cái |
|---------------------|-------------|-----------------|-----------------|
| Ghi nhận cộng điểm | `POST /api/v1/bonus-points` | `{ "user_ids": [12], "points": 10, "type": "...", "reason": "..." }` | Thêm bút toán `AWARD` (`+10`) |
| Thu hồi / Đảo bút toán | `POST /api/v1/bonus-points/{id}/reverse` | `{ "reason": "Lý do thu hồi điểm (bắt buộc)" }` | Thêm bút toán `REVERSAL` (`-orig.points`, `reference_entry_id = id`) |
| Xem sổ cái & điểm ròng | `GET /api/v1/bonus-points` | `?user_id=12&entry_type=...&month=...&year=...` | Trả danh sách bút toán kèm tổng điểm ròng (`SUM(points)`) |

*(Loại bỏ `PUT /bonus-points/{id}`, `DELETE /bonus-points/{id}`, `PUT /bonus-points/{id}/restore`).*
