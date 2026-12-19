# Danh sách Tác vụ (Tasks): PHA 7 — Kiểm định Hệ thống, Đồng bộ Hợp đồng Frontend & Nghiệm thu (Cutover Gate)

**Input**: Design documents from `/specs/084-phase7-cutover-and-fe-sync/`
**Prerequisites**: [plan.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/084-phase7-cutover-and-fe-sync/plan.md), [spec.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/084-phase7-cutover-and-fe-sync/spec.md), [research.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/084-phase7-cutover-and-fe-sync/research.md), [data-model.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/084-phase7-cutover-and-fe-sync/data-model.md), [cutover-checklist.md](file:///Users/nguyenhuynh/Documents/dut-ai-manager/specs/084-phase7-cutover-and-fe-sync/contracts/cutover-checklist.md)

**Format**: `[ID] [P?] [Story] Description`
- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: Ánh xạ tới User Story trong `spec.md` (`US1` = Quality & Constitution Cleanup, `US2` = Concurrency & Resilience, `US3` = OpenAPI & Frontend Sync + E2E Smoke)

---

## Phase 1: User Story 1 — Khóa Chất lượng Kiến trúc, Kiểu tĩnh & Hiến pháp v1.15.0 trên Toàn bộ `backend/app/`

**Goal**: Loại bỏ 100% các dòng `class Config:`, `# noqa`, `hasattr`, `getattr`, `# type: ignore` còn sót lại từ Pha 2–3 trên `backend/app/`, đạt xanh tuyệt đối `tach`, `ruff`, `ty` cho toàn bộ 16/16 modules và tầng lõi.

**Independent Test**: `grep -rnE "(# noqa|hasattr\(|getattr\(|type: ignore|class Config:)" backend/app --exclude-dir=__pycache__` trả về 0 dòng; `ruff check app/`, `ty check`, và `pytest tests/architecture/ tests/unit/architecture/` đạt 100% xanh.

- [X] T001 [P] [US1] Dọn sạch `# noqa: BLE001` tại `backend/app/auth/application/event_handlers/on_account_created.py`, `backend/app/auth/application/event_handlers/on_password_reset_requested.py`, `backend/app/auth/application/commands/authenticate_zalo_phone.py`, và `backend/app/auth/infrastructure/token_verifier.py` bằng cách bắt đúng nhóm ngoại lệ cụ thể (`smtplib.SMTPException`, `OSError`, `httpx.HTTPError`, `jwt.PyJWTError`, `ValueError`, `KeyError`)
- [X] T002 [P] [US1] Dọn sạch `# noqa: BLE001` và `# noqa: C901` tại `backend/app/user/application/commands/import_users.py` và `backend/app/user/application/commands/update_user.py` bằng cách tách helper gọn và bắt ngoại lệ cụ thể
- [X] T003 [P] [US1] Chuyển `class Config:` của `UserInfoResponse` sang `model_config = ConfigDict(from_attributes=True)` trong `backend/app/shared/application/response.py` và loại bỏ `# noqa: DTZ007` trong `backend/app/shared/domain/datetime_types.py`
- [X] T004 [P] [US1] Loại bỏ `getattr`/`hasattr` và `# noqa` trong `backend/app/shared/infrastructure/outbox_model.py`, `backend/app/shared/infrastructure/notification/web_push_channel.py`, `backend/app/shared/infrastructure/notification/in_app_channel.py`, `backend/app/shared/infrastructure/tts_service.py`, và `backend/app/shared/infrastructure/audio_utils.py`
- [X] T005 [US1] Rà soát xem `backend/app/shared/infrastructure/sqlalchemy_query_builder.py` còn module nào sử dụng không — nếu không còn thì xóa sạch, nếu còn thì tái cấu trúc bỏ `# noqa: C901` và `getattr`/`hasattr`
- [X] T006 [US1] Chạy kiểm định cổng 1: `ruff check app/`, `ty check` toàn bộ 16 modules + core + shared + worker, `pytest tests/architecture/ tests/unit/architecture/ -v`, và xác nhận `0` `# noqa`/`hasattr`/`getattr`/`type: ignore`/`class Config:` trong `backend/app/`

**Checkpoint**: Toàn bộ `backend/app/` sạch 100% Hiến pháp v1.15.0 và 16/16 modules xanh ranh giới.

---

## Phase 2: User Story 2 — Concurrency & Resilience Suite (`backend/tests/integration/phase7/`)

**Goal**: Chứng minh hệ thống chịu được tranh chấp cao (20–50 requests tranh 1 ghế cuối) và phục hồi sự cố Outbox khi ngắt kết nối Discord/Redis mà không mất hay trùng lặp dữ liệu.

**Independent Test**: Chạy `POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/integration/phase7/test_concurrency_seat_contention.py tests/integration/phase7/test_resilience_outbox_recovery.py -v` đạt 100% PASSED (`0 skipped`).

- [X] T007 [US2] Tạo fixtures cho bộ test Pha 7 trong `backend/tests/integration/phase7/conftest.py` (tái sử dụng cơ chế tạo isolated PostgreSQL test DB như Pha 5/6)
- [X] T008 [P] [US2] Viết `backend/tests/integration/phase7/test_concurrency_seat_contention.py` kiểm thử: (a) 25 concurrent `JOIN_MEETING` tranh 1 ghế cuối $\rightarrow$ chính xác 1 `APPROVED`, 24 `CapacityExceededError`, ghế = 0, tổng đơn = 1; (b) 20 concurrent `CHANGE_MEETING` từ buổi A sang buổi B còn 1 ghế $\rightarrow$ chính xác 1 chuyển sang B, 19 giữ nguyên ghế buổi A
- [X] T009 [P] [US2] Viết `backend/tests/integration/phase7/test_resilience_outbox_recovery.py` kiểm thử: (a) giả lập lỗi kết nối Discord ở 2 lần relay đầu rồi khôi phục ở lần 3 $\rightarrow$ Outbox retry backoff và gửi bù 100% đúng 1 lần (0 trùng lặp); (b) giả lập sự kiện vào `DEAD_LETTER` và gọi Replay gửi lại thành công; (c) giả lập failover Leader Redis cho `WorkerCronCoordinator`

**Checkpoint**: Concurrency & Resilience Suite xanh 100% trên PostgreSQL thật.

---

## Phase 3: User Story 3 — Đồng bộ OpenAPI $\rightarrow$ Web Frontend (`frontend/`)

**Goal**: Xuất `openapi.json` mới nhất từ Backend 16/16 modules, sinh tự động `frontend/src/types/api.generated.d.ts`, cập nhật các services/hooks/UI của Frontend khớp REST API v2, và đạt `0` lỗi `tsc -b && npm run build`.

**Independent Test**: Chạy `cd frontend && npx tsc -b && npm run build` thành công với 0 lỗi TypeScript và 0 lỗi Vite build.

- [X] T010 [US3] Xuất đặc tả OpenAPI từ Backend mới (`create_app().openapi()` hoặc khởi chạy tạm FastAPI cổng `8001`) và chạy `cd frontend && npm run generate:api` để cập nhật `frontend/src/types/api.generated.d.ts`
- [X] T011 [P] [US3] Đồng bộ tính năng đơn xin phép trên `frontend/src/features/` (cập nhật đường dẫn hủy sang `POST /permissions/{id}/cancel`, thêm hành động `approve`/`reject` cho Admin, hiển thị cột/badge `status` `SUBMITTED`/`APPROVED`/`REJECTED`/`CANCELLED` trên bảng & chi tiết đơn)
- [X] T012 [P] [US3] Đồng bộ tính năng vi phạm (`frontend/src/features/violations/`) sang API v2 sổ cái bất biến (`POST /violations/{entry_id}/waive`, `POST /violations/bulk-waive`, `GET /violations/balance/{user_id}`, hiển thị `entry_type` `CHARGE`/`WAIVER`)
- [X] T013 [P] [US3] Đồng bộ tính năng điểm thưởng (`frontend/src/features/activity/`) sang API v2 sổ cái bất biến (`POST /bonus-points/{entry_id}/reverse`, `GET /bonus-points/balance/{user_id}`, hiển thị `entry_type` `AWARD`/`REVERSAL`)
- [X] T014 [US3] Rà soát và sửa toàn bộ lỗi kiểu TypeScript/endpoint phát sinh từ `api.generated.d.ts` mới ở các features còn lại trên `frontend/src/features/` (`users`, `rbac`, `teams`, `meeting`, `homework`, `duty`, `billing`, `expense`, `notification`, `academic-report`, `chatbot`, `dashboard`, `trash`)
- [X] T015 [US3] Chạy `cd frontend && npx tsc -b && npm run build` (và `npm run lint` cho các file đã sửa) xác nhận 0 lỗi TypeScript và bundle production build xanh 100%

**Checkpoint**: Web Frontend đồng bộ 100% với OpenAPI của Backend mới và build production thành công.

---

## Phase 4: E2E Smoke Test & Nghiệm thu Cutover Gate

**Goal**: Chạy kịch bản Smoke Test đầu-cuối xuyên suốt 16/16 modules và thực hiện tổng kiểm định toàn bộ hệ thống trước khi kết thúc đợt đại tu.

- [X] T016 [US3] Viết `backend/tests/integration/phase7/test_e2e_smoke_cutover.py` kiểm thử kịch bản đầu-cuối qua FastAPI HTTP Gateway (`httpx.AsyncClient` + `ASGITransport`) + Worker Outbox trên PostgreSQL thật: tạo user $\rightarrow$ Worker provision account/role $\rightarrow$ login JWT $\rightarrow$ tạo team/meeting/homework/duty $\rightarrow$ gửi & hủy đơn xin phép $\rightarrow$ vi phạm + gỡ phạt `waive` & điểm thưởng + `reverse` $\rightarrow$ hóa đơn `billing` + SePay webhook $\rightarrow$ `report` & `chatbot` Principal isolation
- [X] T017 Chạy toàn bộ bộ kiểm thử hồi quy Pha 1–7 (`POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/architecture/ tests/unit/architecture/ tests/integration/phase2/ tests/integration/phase3/ tests/integration/phase4/ tests/integration/phase5/ tests/integration/phase6/ tests/integration/phase7/ -v`) đảm bảo `0 failed, 0 skipped`
- [X] T018 Hoàn tất kiểm tra theo `specs/084-phase7-cutover-and-fe-sync/contracts/cutover-checklist.md` (Backend `ruff` + `ty` + `0 # noqa` + `pytest`, Frontend `tsc -b && npm run build`)

---

## Dependencies & Execution Order

1. **Phase 1 (`T001`–`T006`)**: Dọn sạch chất lượng Backend trước khi chạy bộ kiểm định cuối và xuất OpenAPI.
2. **Phase 2 (`T007`–`T009`)** và **Phase 3 (`T010`–`T015`)**: Có thể chạy **song song** sau khi xong Phase 1 (Backend Concurrency/Resilience suite không chặn Frontend OpenAPI sync).
3. **Phase 4 (`T016`–`T018`)**: Chạy cuối cùng để chốt toàn bộ Cutover Gate.

## Implementation Strategy

- **Clean Backend First**: Xong `T001`–`T006` để khóa 0 lỗi tĩnh và 0 vi phạm Hiến pháp v1.15.0.
- **Parallel Verification & FE Sync**: Song song viết Concurrency/Resilience suite (`T007`–`T009`) và đồng bộ OpenAPI + Web Frontend (`T010`–`T015`).
- **Final Cutover Gate**: Chạy E2E Smoke Test (`T016`) + toàn bộ hồi quy Pha 1–7 (`T017`–`T018`) để chính thức khép lại đợt đại tu 7 pha.
