# Hướng Dẫn Kiểm Định & Nghiệm Thu Cổng Khóa Pha 1 (`quickstart.md`)

**Feature**: `078-phase1-backend-architecture-contracts` | **Date**: 2026-12-16

Pha 1 là cổng khóa thiết kế & lược đồ dữ liệu đích của mô hình thác nước. Toàn bộ các bài kiểm chứng dưới đây **PHẢI PASS 100%** trước khi chuyển sang Pha 2.

---

## 1. Tài Liệu Tham Chiếu Cốt Lõi
- Lược đồ dữ liệu đích & quy tắc Backfill: [data-model.md](./data-model.md)
- Hợp đồng ranh giới 16 modules & DAG 10 bậc: [contracts/module-contracts.md](./contracts/module-contracts.md)
- Từ điển `DomainError`, che dấu log & REST API v2: [contracts/domain-errors-and-rest-v2.md](./contracts/domain-errors-and-rest-v2.md)

---

## 2. Kiểm Định Ranh Giới Kiến Trúc & Biểu Đồ DAG (0 Vòng Lặp)

Chạy bộ kiểm thử Fitness Functions cho `tach.toml`, 16 tệp `app/*/contracts.py`, `app/shared/domain/exceptions.py`, `app/shared/domain/redaction.py` và `app/core/principal.py`:

```bash
cd backend
.venv/bin/pytest tests/architecture/test_architecture_fitness.py -v
```

**Kỳ vọng**:
- Xác nhận đồ thị 16 modules trong `backend/tach.toml` là DAG hợp lệ (0 chu trình phụ thuộc).
- Xác nhận đủ 16/16 tệp `app/<module>/contracts.py` tồn tại, import thành công, mọi DTO đều `frozen=True`, mọi Port là `Protocol` với phương thức `async def`.
- Xác nhận 0 tệp nào trong `contracts.py`, `exceptions.py`, `redaction.py`, `principal.py` có import từ `fastapi`, `starlette`, `sqlalchemy`, hay bất kỳ `.infrastructure.` / `.application.` nào.

---

## 3. Kiểm Định Chuỗi Alembic Migrations (`050` $\rightarrow$ `053`) & Đối Soát Zero-Loss Backfill

Chạy bộ kiểm thử migration nâng cấp, đối soát dữ liệu và hạ cấp:

```bash
cd backend
.venv/bin/pytest tests/unit/architecture/test_phase1_migrations_and_backfill.py -v
```

**Kỳ vọng**:
1. Độ dài mọi mã `revision` (`050_create_outbox_events`, `051_meeting_self_roster_v2`, `052_permission_state_machine`, `053_violation_bonus_ledgers`) đều `<= 32` ký tự.
2. **Đối soát Zero-Loss Backfill**:
   - `meeting_participants`: thành viên có đơn `ABSENCE` cũ (`is_deleted = FALSE`) được gán `has_excused_absence = TRUE`; thành viên có đơn `LATE` cũ (`is_deleted = FALSE`) được gán đúng `excused_late_until`. Số ghế trống tính tự chủ khớp 100% với công thức cũ.
   - `permission_requests`: đơn cũ `is_deleted = FALSE` chuyển thành `status = 'APPROVED'`; đơn cũ `is_deleted = TRUE` chuyển thành `status = 'CANCELLED'` kèm `cancelled_at = updated_at`.
   - `bonus_points`: các dòng `is_deleted = TRUE` bị dọn sạch hoàn toàn; tổng `SUM(points)` của từng thành viên trước và sau migration khớp 100%.
   - `violations`: các dòng `is_deleted = TRUE` không gắn hóa đơn bị dọn sạch; dòng `is_deleted = TRUE` đang được `invoice_items.reference_id` trỏ tới vẫn được giữ làm bút toán `CHARGE (+1)` kèm tự động sinh 1 bút toán `WAIVER (-1)` trỏ về nó -> tổng `SUM(weight_delta)` của từng thành viên khớp 100% với số lỗi hiệu lực cũ và không đứt liên kết hóa đơn.
3. **Kiểm chứng Downgrade**: Hạ cấp ngược `053 -> 052 -> 051 -> 050 -> 049` thành công không lỗi.

---

## 4. Kiểm Định Từ Điển `DomainError`, `AuthPrincipal` & Lint

```bash
cd backend
.venv/bin/pytest tests/unit/architecture/test_domain_errors_and_principal.py -v
.venv/bin/ruff check app/*/contracts.py app/shared/domain/exceptions.py app/shared/domain/redaction.py app/core/principal.py alembic/versions/05*.py
```

**Kỳ vọng**: 100% tests pass, `ruff check` sạch lỗi (`All checks passed!`).
