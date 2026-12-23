# Đặc tả Yêu cầu: PHA 7 — Kiểm định Hệ thống, Đồng bộ Hợp đồng Frontend & Nghiệm thu (Cutover Gate)

**Feature Branch**: `084-phase7-cutover-and-fe-sync`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "PHA 7: Kiểm định Hệ thống, Đồng bộ Hợp đồng Frontend & Nghiệm thu (Cutover Gate) — Kiểm định Ranh giới & Kiểu tĩnh, Concurrency & Resilience Suite (20-50 requests tranh 1 ghế cuối, ngắt kết nối Discord/Redis phục hồi Outbox), Đồng bộ OpenAPI -> Frontend (npm run generate:api, npm run build, cập nhật UI hiển thị status đơn xin phép & API v2) & E2E Smoke Test"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Khóa Chất lượng Kiến trúc, Kiểu tĩnh & Dọn sạch Cảnh báo Toàn Hệ thống (Priority: P1)

Đội ngũ kỹ thuật có thể chạy một lệnh kiểm định tổng thể toàn bộ 16 phân hệ Backend và xác nhận 0 vi phạm ranh giới phụ thuộc, 0 lỗi kiểm tra tĩnh/kiểu, 0 cảnh báo cấu hình cũ (`class Config:`), và 0 vi phạm Hiến pháp v1.15.0 (`# noqa`, `hasattr`, `getattr`, `# type: ignore`) trên toàn bộ mã nguồn ứng dụng.

**Why this priority**: Trước khi mở lại phát triển tính năng mới, hàng rào chất lượng phải sạch tuyệt đối trên cả 16/16 modules và tầng lõi (`core/`, `shared/`, `worker/`) để mọi PR về sau không thể làm thoái hóa kiến trúc.

**Independent Test**: Có thể kiểm thử độc lập bằng cách chạy bộ kiểm thử kiến trúc, kiểm tra lint, kiểm tra kiểu tĩnh, và quét quy tắc Hiến pháp trên toàn bộ `backend/app/`.

**Acceptance Scenarios**:

1. **Given** toàn bộ 16 phân hệ đã nằm trong danh sách bảo vệ nghiêm ngặt, **When** chạy kiểm tra ranh giới phụ thuộc và kiểm thử kiến trúc, **Then** đạt 0 vi phạm DAG, 0 import chéo ngoài cổng công khai, và 0 rò rỉ framework vào tầng nghiệp vụ/ứng dụng.
2. **Given** toàn bộ mã nguồn `backend/app/` (bao gồm cả phần lõi và các module di cư từ Pha 2–3), **When** chạy kiểm tra lint, kiểu tĩnh và rà soát Hiến pháp v1.15.0, **Then** đạt 0 lỗi, 0 `class Config:` cũ, 0 `# noqa`, 0 `hasattr`/`getattr` lách kiểu tĩnh, và 0 `# type: ignore`.

---

### User Story 2 - Kiểm định Tải Tranh chấp & Khả năng Phục hồi Sự cố (Concurrency & Resilience Suite) (Priority: P1)

Hệ thống chứng minh được độ tin cậy cao dưới tải tranh chấp thực tế và sự cố hạ tầng bên ngoài: 20–50 yêu cầu gửi đồng thời tranh 1 ghế cuối cùng của buổi sinh hoạt luôn đảm bảo toàn vẹn sức chứa; khi dịch vụ thông báo/hạ tầng (Discord/Redis) bị gián đoạn tạm thời rồi phục hồi, Outbox Worker tự động thử lại và gửi bù đầy đủ 100% không trùng lặp.

**Why this priority**: Đây là hai rủi ro vận hành nghiêm trọng nhất trong thực tế (âm ghế sinh hoạt khi mở đăng ký đông người, và mất/trùng thông báo khi mạng chập chờn).

**Independent Test**: Có thể kiểm thử độc lập bằng bộ test chịu tải & mô phỏng sự cố chạy trên PostgreSQL thật.

**Acceptance Scenarios**:

1. **Given** một buổi sinh hoạt chỉ còn duy nhất 1 ghế trống, **When** 20 đến 50 học viên gửi đồng thời yêu cầu `JOIN_MEETING` hoặc `CHANGE_MEETING`, **Then** có chính xác 1 yêu cầu thành công được ghi danh và tạo đơn `APPROVED`, toàn bộ các yêu cầu còn lại bị từ chối với lỗi hết chỗ (`CapacityExceededError`), số ghế trống cuối cùng bằng 0 và không phát sinh bản ghi đơn hay ghế mồ côi.
2. **Given** sự kiện thông báo được ghi vào Outbox trong khi kênh Discord (hoặc kết nối Redis điều phối) đang bị ngắt kết nối giả lập, **When** dịch vụ hoạt động trở lại và Worker tiếp tục chu kỳ chạy, **Then** toàn bộ sự kiện bị lỗi tạm thời được thử lại theo backoff và gửi bù thành công 100% đúng 1 lần, không mất sự kiện và không gửi trùng.

---

### User Story 3 - Đồng bộ Hợp đồng OpenAPI $\rightarrow$ Web Frontend & E2E Smoke Test (Priority: P1)

Người dùng cuối trên Web Frontend có thể sử dụng trơn tru toàn bộ các màn hình chính (đăng nhập, buổi sinh hoạt, bài tập, trực nhật, đơn xin phép với trạng thái `status` và hành động duyệt/từ chối/hủy mới, sổ cái vi phạm `waive` & điểm thưởng `reverse`, báo cáo, hóa đơn, chatbot) với kiểu TypeScript sinh tự động 100% từ OpenAPI của Backend mới và bản build production hoàn toàn không lỗi.

**Why this priority**: Pha 1–6 đã chuẩn hóa REST API v2 ở Backend; đồng bộ hóa OpenAPI và Web Frontend là điều kiện bắt buộc để toàn bộ hệ thống vận hành đầu-cuối sẵn sàng bàn giao (Cutover).

**Independent Test**: Có thể kiểm thử độc lập bằng cách sinh lại schema TypeScript từ `openapi.json`, chạy kiểm tra kiểu TypeScript + production build trên `frontend/`, và chạy kịch bản Smoke Test đầu-cuối trên toàn bộ luồng chính.

**Acceptance Scenarios**:

1. **Given** Backend mới khởi động đủ 16/16 phân hệ, **When** xuất đặc tả OpenAPI mới nhất và chạy sinh kiểu tự động trên Frontend, **Then** bộ kiểu API trên Frontend khớp 100% với hợp đồng Backend mà không có kiểu viết tay trùng lặp.
2. **Given** các màn hình Frontend tiêu thụ API v2 mới (như đơn xin phép có cột `status` + nút duyệt/từ chối/hủy, gỡ phạt vi phạm `waive`, hoàn tác điểm thưởng `reverse`), **When** cập nhật các service/hook/UI liên quan và chạy biên dịch + build production, **Then** đạt 0 lỗi TypeScript và build thành công hoàn chỉnh.
3. **Given** toàn bộ Backend + Worker + Frontend đã đồng bộ, **When** chạy kịch bản Smoke Test đầu-cuối (đăng nhập $\rightarrow$ tạo buổi họp $\rightarrow$ gửi & hủy đơn xin phép $\rightarrow$ điểm danh/quá hạn $\rightarrow$ ghi & gỡ phạt sổ cái $\rightarrow$ báo cáo & chatbot), **Then** tất cả luồng chính hoạt động nhất quán từ đầu đến cuối.

---

### Edge Cases

- Thay đổi đường dẫn hoặc payload API v2 giữa Backend cũ và mới (ví dụ: `POST /permissions/{id}/cancel` thay cho `DELETE /permissions/{id}`, `POST /violations/{id}/waive` thay cho `DELETE /violations/{id}`, `POST /bonus-points/{id}/reverse` thay cho `DELETE /bonus-points/{id}`): Mọi service gọi API tương ứng trên `frontend/` phải được cập nhật đồng bộ, không để lại đường dẫn chết gây lỗi 404/405.
- Kịch bản tranh chấp 20–50 request đồng thời với `CHANGE_MEETING` (nhiều học viên cùng rời buổi A để giành 1 ghế cuối buổi B): Các học viên thất bại phải giữ nguyên ghế ở buổi A, không ai bị mất cả hai buổi.
- Chạy quá số lần retry tối đa khi kênh ngoài chết hẳn: Sự kiện chuyển sang `DEAD_LETTER` và có thể phát lại (Replay) thành công ngay khi dịch vụ khôi phục.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI làm sạch toàn bộ các điểm còn tồn đọng về Hiến pháp v1.15.0 trên toàn bộ `backend/app/` (loại bỏ `class Config:` cũ, loại bỏ toàn bộ `# noqa`, `hasattr`, `getattr`, `# type: ignore` còn sót ở `app/auth/`, `app/user/`, `app/shared/`).
- **FR-002**: Hệ thống PHẢI bổ sung bộ kiểm thử tải tranh chấp & phục hồi sự cố (`Concurrency & Resilience Suite`) trên PostgreSQL thật: kiểm chứng 20–50 tác vụ đồng thời tranh 1 ghế cuối (`JOIN_MEETING` & `CHANGE_MEETING`), và kiểm chứng Outbox tự động phục hồi + gửi bù 100% không trùng lặp khi gián đoạn Discord/Redis.
- **FR-003**: Hệ thống PHẢI xuất `openapi.json` từ ứng dụng Backend mới (đủ 16/16 modules) và chạy `npm run generate:api` trên `frontend/` để cập nhật nguồn chân lý kiểu TypeScript duy nhất (Hiến pháp XVI).
- **FR-004**: Web Frontend (`frontend/`) PHẢI được cập nhật đồng bộ với mọi thay đổi hợp đồng REST API v2 của Backend (đơn xin phép hiển thị trạng thái `status` + thao tác duyệt/từ chối/hủy; vi phạm hỗ trợ gỡ phạt `waive`/`bulk-waive`; điểm thưởng hỗ trợ hoàn tác `reverse`; và các trường DTO thay đổi nếu có) và vượt qua `tsc` + `npm run build` với 0 lỗi.
- **FR-005**: Hệ thống PHẢI có và chạy thành công bộ kịch bản E2E Smoke Test đầu-cuối xác minh luồng xuyên suốt toàn bộ 16 phân hệ Backend (Gateway + Worker + PostgreSQL) trước khi chính thức đóng đợt đại tu.

### Key Entities

- **OpenAPI Contract (`openapi.json` & generated TypeScript schema)**: Hợp đồng API duy nhất đồng bộ giữa 16 phân hệ Backend và Web Frontend.
- **Cutover Gate Verification Report**: Kết quả kiểm định tổng hợp (kiến trúc, tĩnh, concurrency, resilience, frontend build, smoke test) xác nhận sẵn sàng mở lại phát triển tính năng mới.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% kiểm tra ranh giới (`tach` / architecture tests), kiểm tra tĩnh (`ruff`, `ty`), và kiểm tra Hiến pháp v1.15.0 (`0` `# noqa`, `0` `hasattr`/`getattr`, `0` `# type: ignore`, `0` `class Config:`) đạt 0 lỗi trên toàn bộ 16/16 phân hệ và tầng lõi của `backend/app/`.
- **SC-002**: Kiểm thử tranh chấp đồng thời với 20–50 yêu cầu tranh 1 ghế cuối cùng đạt tỷ lệ thành công chính xác `1/N` (0 âm ghế, 0 bản ghi mồ côi), và kiểm thử phục hồi sự cố Discord/Redis gửi bù thành công 100% sự kiện Outbox với 0 bản sao trùng lặp.
- **SC-003**: Web Frontend (`frontend/`) sinh lại kiểu thành công từ OpenAPI mới, hiển thị và thao tác đúng các hợp đồng API v2, đạt 0 lỗi biên dịch TypeScript và 0 lỗi `npm run build`.
- **SC-004**: 100% bộ kiểm thử tích hợp Pha 1–7 và kịch bản E2E Smoke Test đầu-cuối chạy xanh (`0 failed`, `0 skipped`) trên PostgreSQL thật.

## Assumptions

- Toàn bộ 16/16 phân hệ Backend đã hoàn tất di cư và đạt trạng thái Converged sau Pha 6 (`153 passed`).
- Zalo Mini App (`zalo-mini-app/`) nằm ngoài phạm vi bắt buộc của đợt đồng bộ Web Frontend ở Pha 7 (hoặc có thể đồng bộ theo sau nếu cần, không chặn cổng nghiệm thu Web Frontend + Backend).
- Môi trường chạy kiểm định có PostgreSQL cục bộ (`127.0.0.1:5444`) và Node.js/npm sẵn sàng cho `frontend/`.
