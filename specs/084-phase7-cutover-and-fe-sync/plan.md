# Kế hoạch Triển khai: PHA 7 — Kiểm định Hệ thống, Đồng bộ Hợp đồng Frontend & Nghiệm thu (Cutover Gate)

**Branch**: `084-phase7-cutover-and-fe-sync` | **Date**: 2026-12-19 | **Spec**: [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/084-phase7-cutover-and-fe-sync/spec.md)

**Input**: Feature specification from `/specs/084-phase7-cutover-and-fe-sync/spec.md`

## Summary

Hoàn tất cổng nghiệm thu cuối cùng (Cutover Gate) cho đợt đại tu kiến trúc Backend: (1) dọn sạch 100% các cảnh báo Hiến pháp v1.15.0 còn sót ở `app/auth/`, `app/user/`, `app/shared/`, (2) xây dựng và chạy bộ kiểm thử **Concurrency (20–50 requests tranh 1 ghế cuối)**, **Resilience (phục hồi Outbox khi ngắt Discord/Redis)**, và **E2E Smoke Test** đầu-cuối trên PostgreSQL thật, và (3) xuất `openapi.json` từ Backend 16/16 modules $\rightarrow$ sinh lại `frontend/src/types/api.generated.d.ts` $\rightarrow$ đồng bộ Frontend với REST API v2 và xác nhận `tsc -b && npm run build` xanh 100%.

## Technical Context

**Language/Version**: Backend Python 3.12+ | Frontend TypeScript 5 / React 19 / Vite  
**Primary Dependencies**: Backend: FastAPI, SQLAlchemy 2.0 Async, Dishka, `pytest`, `ruff`, `ty` | Frontend: `openapi-typescript`, `@tanstack/react-query`, `antd`, `axios`, `tsc`, `vite`  
**Storage**: PostgreSQL (head `053_violation_bonus_ledgers`) + Redis  
**Testing**: `pytest` + `pytest-asyncio` trên PostgreSQL thật (`127.0.0.1:5444`), `ruff`, `ty`, `tsc -b`, `vite build`  
**Target Platform**: Full-stack Web Application (FastAPI Gateway + Worker + React SPA)  
**Project Type**: Web application (`backend/` + `frontend/`)  
**Performance Goals**: 20–50 concurrent enrollment requests hoàn tất sạch không deadlock/timeout; build production Frontend không lỗi.  
**Constraints**: 0 `# noqa`, 0 `class Config:`, 0 `hasattr`/`getattr`, 0 `# type: ignore` toàn `backend/app/`; 0 manual duplicate API types trên `frontend/`; tuân thủ Hiến pháp XVI & XX.  
**Scale/Scope**: Dọn sạch 11 file nhỏ ở `backend/app/`, tạo bộ test `backend/tests/integration/phase7/`, cập nhật `frontend/src/types/api.generated.d.ts` và các features Frontend tiêu thụ API v2.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I–XV, XVII–XIX**: Đạt — Giữ vững 16/16 modules trên `tach.toml`, không phá vỡ bất kỳ hợp đồng nào đã khóa.
- **VIII (Frontend Component Modularity)**: Đạt — Mọi cập nhật UI trên `frontend/src/features/` giữ cấu trúc tách component gọn gàng.
- **XVI (Single Source of Truth API Contracts & Automated Type Sync)**: Đạt — Sinh tự động `frontend/src/types/api.generated.d.ts` từ `openapi.json` của Backend mới, không viết tay kiểu trùng lặp.
- **XX (Zero `# noqa` & Static Check Suppression)**: Đạt — Quét sạch 100% các `# noqa` cũ từ Pha 2–3 còn sót lại trên `backend/app/`.

*Post-Design Re-check*: Đạt 100% Hiến pháp v1.15.0.

## Project Structure

### Documentation (this feature)

```text
specs/084-phase7-cutover-and-fe-sync/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
├── contracts/
│   └── cutover-checklist.md
└── tasks.md             # Sinh bởi /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── auth/            # Dọn # noqa ở event_handlers, authenticate_zalo_phone, token_verifier
│   ├── user/            # Dọn # noqa ở import_users, update_user
│   └── shared/          # Dọn class Config: ở response.py, # noqa/hasattr/getattr ở shared/
└── tests/
    └── integration/
        └── phase7/
            ├── conftest.py
            ├── test_concurrency_seat_contention.py   # 25 JOIN_MEETING & 20 CHANGE_MEETING tranh 1 ghế
            ├── test_resilience_outbox_recovery.py    # Ngắt Discord/Redis giả lập -> gửi bù 100%
            └── test_e2e_smoke_cutover.py             # Smoke test đầu-cuối 16 modules (HTTP + Worker)

frontend/
└── src/
    ├── types/
    │   └── api.generated.d.ts                        # Sinh tự động từ openapi.json mới
    └── features/
        ├── meeting/ & permission-request             # Đồng bộ status đơn & approve/reject/cancel
        ├── violations/                               # Đồng bộ waive / bulk-waive & sổ cái
        ├── activity/                                 # Đồng bộ reverse điểm thưởng & sổ cái
        └── (các feature khác phát sinh lỗi tsc)      # Đồng bộ 100% để tsc -b && npm run build xanh
```

**Structure Decision**: Không thay đổi cấu trúc thư mục; tập trung dọn sạch chất lượng toàn cục, bổ sung bộ kiểm định `tests/integration/phase7/`, và đồng bộ hợp đồng OpenAPI lên `frontend/`.

## Complexity Tracking

Không có vi phạm Hiến pháp nào cần giải trình.
