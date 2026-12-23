# Mô hình Dữ liệu & Delta Hợp đồng (Phase 1): PHA 7

**Feature**: `084-phase7-cutover-and-fe-sync` | **Date**: 2026-12-19

> Không có thay đổi lược đồ cơ sở dữ liệu (Alembic head giữ nguyên tại `053_violation_bonus_ledgers`).

## Tổng hợp Delta Hợp đồng API v2 cần đồng bộ lên Web Frontend

| Phân hệ | Hợp đồng Cũ (v1) | Hợp đồng Mới (v2 — Backend Pha 3–6) | Thay đổi trên `frontend/` |
|---|---|---|---|
| `permission_request` | `DELETE /permissions/{id}` (soft-delete), không có `status` | `status`: `SUBMITTED \| APPROVED \| REJECTED \| CANCELLED`; `POST /permissions/{id}/approve`, `POST /permissions/{id}/reject`, `POST /permissions/{id}/cancel` | Cập nhật service/hooks, hiển thị badge/cột `status`, nút hủy/duyệt/từ chối |
| `violation` | `DELETE /violations/{id}`, `POST /violations/bulk-delete`, `PUT /{id}/restore` | Sổ cái `entry_type`: `CHARGE \| WAIVER`, `weight_delta`, `reference_entry_id`; `POST /violations/{entry_id}/waive`, `POST /violations/bulk-waive`, `GET /violations/balance/{user_id}` | Cập nhật service/hooks sang `waive` / `bulk-waive`, hiển thị loại bút toán |
| `bonus_point` | `DELETE /bonus-points/{id}`, `PUT /{id}/restore` | Sổ cái `entry_type`: `AWARD \| REVERSAL`, `reference_entry_id`; `POST /bonus-points/{entry_id}/reverse`, `GET /bonus-points/balance/{user_id}` | Cập nhật service/hooks sang `reverse`, hiển thị loại bút toán |
| `rbac` | Gán role trong `POST/PUT /users` | Tách sang `GET /rbac/users/{user_id}/roles` và `PUT /rbac/users/{user_id}/roles` | Đồng bộ form/hook gán vai trò người dùng nếu bị ảnh hưởng |
| Tất cả 16 modules | `src/types/api.generated.d.ts` cũ (trước đại tu) | Sinh tự động lại từ `http://127.0.0.1:8001/api/v1/openapi.json` | Chạy `npm run generate:api`, sửa toàn bộ lỗi `tsc -b` và `npm run build` |
