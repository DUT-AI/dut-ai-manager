# Implementation Plan: Trang Trí Giao Diện Giáng Sinh Phong Cách Thị Trấn Bắc Cực (Web & PWA)

**Branch**: `074-christmas-ui-theme` | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/074-christmas-ui-theme/spec.md`

---

## Summary

Triển khai chủ đề Giáng sinh nhẹ nhàng, tinh tế theo phong cách **Thị trấn Bắc Cực ở 4 Góc (Storybook Corners)** cho ứng dụng **Web & PWA** (`frontend/`) của **DUT AI Manager**, hoàn toàn không chỉnh sửa Backend hay Zalo Mini App.

Giải pháp kỹ thuật gói gọn toàn bộ logic và minh họa vào một feature module độc lập `frontend/src/features/seasonal-theme/` và gắn kết mỏng (conditional rendering) vào đúng 5 điểm chạm hiện có:

1. **Quản lý vòng đời mùa lễ & tùy chọn cá nhân (`SeasonalThemeProvider`)**: Điều khiển bật/tắt toàn hệ thống qua biến môi trường `VITE_SEASONAL_THEME` (`auto` | `christmas` | `off`) với khung ngày tự động `01/12`–`02/01` theo múi giờ Việt Nam (`Asia/Ho_Chi_Minh`, `UTC+7`), ghi nhớ chế độ tuyết cá nhân (`full` | `header` | `off`) an toàn qua `localStorage`, tôn trọng `prefers-reduced-motion`, và cập nhật động favicon tab trình duyệt.
2. **Nhận diện Robot Noel & PWA Assets**: Tạo bộ Inline SVG linh vật robot DUT AI đội mũ ông già Noel & quàng khăn đỏ (giữ nguyên dáng và màu `#0a2e6c`), xuất icon tĩnh PWA `192×192` và `512×512` (sao lưu bản gốc trong `frontend/public/icons/default/` để hoàn nguyên nhanh sau lễ) và favicon `/logo-christmas.svg`.
3. **Động cơ tuyết & hộp quà rơi nhẹ (`SnowfallCanvas`)**: HTML5 `<canvas>` 2D thuần (`pointer-events-none`, DPR tối đa `2`, tự dừng khi tab ẩn), hỗ trợ cả chế độ phủ toàn trang (tự đổi màu hạt sáng/xanh băng theo nền tối Header vs nền sáng nội dung) và chế độ chỉ rơi trong nền tối Header.
4. **Thanh tiêu đề đêm đông & Thẻ tiểu cảnh nhà gỗ Sidebar**: Dây đèn fairy-light thở dịu, xe trượt tuyết kéo bởi hai tuần lộc lướt ngang Header, nút `❄️` chuyển nhanh 3 chế độ tuyết; nâng cấp hộp `ONLINE` đáy Sidebar (desktop Sider & mobile Drawer) thành tiểu cảnh nhà gỗ sáng đèn, khói nhẹ, 2 cây thông, trăng khuyết, robot Noel kèm đếm ngược Giáng sinh không âm theo giờ Việt Nam.
5. **Nhân vật tương tác nhẹ ở các góc (`HomePage`, `FloatingChatButton`, `LoginPage`)**: Huy hiệu mùa lễ cạnh lời chào, chú tuần lộc Rudolph ló đầu mép trên phải `MonthSummaryCard` (mũi sáng dịu khi hover), mũ Noel nhỏ trên nút chat nổi kèm chú người tuyết vẫy tay có bong bóng lời chúc luân phiên (tự ẩn khi mở chat), vòng nguyệt quế & đồi tuyết trên `LoginPage`, và miễn trừ hoàn toàn tuyến `/dashboard/robot/*`.

---

## Technical Context

**Language/Version**: TypeScript 5.9.3 · React 19.2.0

**Primary Dependencies**:
- Có sẵn trong `frontend/package.json`: Vite 7.2.4, Ant Design 6.1.4, Tailwind CSS 4.1.18, React Router 7.11.0, Lucide React 1.72.0, ESLint 9.39.1, Playwright Test 1.58.2
- **0 dependency runtime mới** (toàn bộ SVG minh họa, `<canvas>` 2D và xử lý múi giờ `Intl.DateTimeFormat` đều dùng Web Platform API gốc)

**Storage**: Client-side `localStorage` (duy nhất 1 key `dutai_christmas_snow_mode`, bọc `try/catch` an toàn). Không thay đổi PostgreSQL / Alembic.

**Testing**: `npm run lint` (`eslint .`), `npm run build` (`tsc -b && vite build`), Playwright E2E (`frontend/e2e/christmas-theme.spec.ts` kiểm tra 3 chế độ tuyết, đếm ngược 4 mốc ngày VN qua `page.clock`, `prefers-reduced-motion`, responsive `375px`/`768px`/`1280px`, miễn trừ `/dashboard/robot`)

**Target Platform**: Modern Web Browsers & PWA (Desktop & Mobile responsive)

**Project Type**: Web application frontend (trong monorepo `backend/`, `frontend/`, `zalo-mini-app/`)

**Performance Goals**: Hiệu ứng `<canvas>` duy trì 60fps ổn định (~22–28 hạt nhẹ), 0ms chặn thao tác (`pointer-events-none`), tạm ngưng `requestAnimationFrame` khi `document.hidden === true`, tổng kích thước code/SVG bổ sung < 25 KB gzipped

**Constraints**:
- Không thay đổi Backend API, Database schema hay Zalo Mini App
- Giữ nguyên khả năng đọc và thao tác của mọi màn hình quản trị hiện hữu (`SC-001`, `SC-003`)
- Hoàn nguyên về giao diện gốc chỉ bằng 1 biến cấu hình `VITE_SEASONAL_THEME=off` (và khôi phục `public/icons/default/` khi gỡ đợt phát hành lễ)
- Tuân thủ toàn bộ các nguyên tắc liên quan của `DUT AI Manager Constitution v1.14.0`

**Scale/Scope**: 1 feature module mới (`frontend/src/features/seasonal-theme/`), 5 điểm gắn kết mỏng trong `frontend/src/`, tài nguyên tĩnh trong `frontend/public/`, 1 file E2E spec trong `frontend/e2e/`

---

## Constitution Check

*GATE: Đánh giá theo `.specify/memory/constitution.md` (v1.14.0) trước Phase 0 và sau Phase 1 design.*

| Nguyên tắc | Đánh giá Trước Design | Đánh giá Sau Phase 1 | Ghi chú tuân thủ |
|---|---|---|---|
| **I–IV, VI–VII, IX, XI–XIII, XVI–XIX** *(thuần Backend/API/Agent/DB)* | N/A | N/A | Tính năng thuần giao diện Frontend & PWA, không có thay đổi Domain/Application/ORM/REST API/EventBus/Notification backend. |
| **V. API Backward Compatibility** | PASS | PASS | Không thay đổi bất kỳ endpoint hay payload nào. |
| **VIII. Frontend Component Modularity** | PASS | PASS | Tách biệt hoàn toàn mọi component Noel thành file riêng trong `frontend/src/features/seasonal-theme/components/`, export sạch qua `components/index.ts` và `index.ts`. Các trang gốc (`DashboardPage`, `HomePage`, `Header`, `LoginPage`, `FloatingChatButton`) chỉ đóng vai trò mount point mỏng, không nhồi nhiều component nội bộ vào 1 file. |
| **X. Zero Redundant Backward Compatibility** | PASS | PASS | Không tạo wrapper/alias trùng lặp; khi `isChristmasActive === false` trả về trực tiếp UI gốc. |
| **XIV. No Fake Optionals & Fail-Fast** | PASS | PASS | `useSeasonalTheme()` throw Error rõ ràng nếu gọi ngoài `SeasonalThemeProvider`. Các hàm thuần túy nhận tham số kiểu tĩnh rõ ràng, không dùng `any`. |
| **XV. Unified Client Networking** | PASS | PASS | Tính năng không thực hiện bất kỳ HTTP request nào. |
| **Production Build Validation (`npm run build`)** | PASS | PASS | Bước xác thực bắt buộc chạy `cd frontend && npm run lint && npm run build` (cùng Playwright E2E). |
| **Security & Zero Secret Leakage** | PASS | PASS | Chỉ dùng biến public `VITE_SEASONAL_THEME`, không chứa thông tin nhạy cảm. |

**Gate Result**: **PASS (100% các nguyên tắc áp dụng đều đạt, 0 vi phạm)**

---

## Project Structure

### Documentation (this feature)

```text
specs/074-christmas-ui-theme/
├── spec.md                       # Đặc tả yêu cầu sản phẩm (/speckit-specify)
├── checklists/
│   └── requirements.md           # Checklist chất lượng đặc tả (16/16 pass)
├── plan.md                       # Tài liệu này (/speckit-plan)
├── research.md                   # Quyết định kỹ thuật Phase 0
├── data-model.md                 # Kiểu dữ liệu & máy trạng thái Phase 1
├── contracts/
│   └── ui-contracts.md           # Hợp đồng Context, Component & PWA Assets Phase 1
├── quickstart.md                 # Hướng dẫn chạy thử & kiểm định E2E Phase 1
└── tasks.md                      # Sẽ được tạo bởi /speckit-tasks
```

### Source Code (repository root)

```text
.env.template                                                            # [MODIFY] Ghi chú biến VITE_SEASONAL_THEME=auto

frontend/
├── index.html                                                           # [MODIFY] Trỏ favicon mặc định đợt lễ sang /logo-christmas.svg
├── public/
│   ├── logo-christmas.svg                                               # [NEW] Favicon vector Robot Noel
│   └── icons/
│       ├── default/
│       │   ├── icon-192x192.png                                         # [NEW] Bản sao lưu gốc icon PWA 192x192
│       │   └── icon-512x512.png                                         # [NEW] Bản sao lưu gốc icon PWA 512x512
│       ├── icon-192x192.png                                             # [MODIFY] Icon PWA Robot Noel 192x192
│       └── icon-512x512.png                                             # [MODIFY] Icon PWA Robot Noel 512x512
├── src/
│   ├── App.tsx                                                          # [MODIFY] Bọc SeasonalThemeProvider & gắn SnowfallCanvas full
│   ├── components/MainLayout/
│   │   └── Header.tsx                                                   # [MODIFY] Logo Noel, ChristmasHeaderDecor & SnowModeToggleButton
│   ├── pages/
│   │   ├── DashboardPage.tsx                                            # [MODIFY] Gắn WinterCabinDioramaCard trong SidebarContent
│   │   └── HomePage.tsx                                                 # [MODIFY] Gắn FestiveGreetingBadge & PeekingReindeerOverlay
│   ├── features/
│   │   ├── auth/pages/
│   │   │   └── LoginPage.tsx                                            # [MODIFY] Logo Noel, LoginWreathOverlay, huy hiệu chúc & LoginWinterCornerScene
│   │   ├── chatbot/components/
│   │   │   └── FloatingChatButton.tsx                                   # [MODIFY] Gắn SantaHatAccent & WavingSnowmanWidget
│   │   └── seasonal-theme/                                              # [NEW] Module trang trí mùa lễ độc lập
│   │       ├── index.ts                                                 # Public barrel export
│   │       ├── seasonal-theme.css                                       # Keyframes (đèn, xe trượt, khói, vẫy tay) + prefers-reduced-motion
│   │       ├── types/
│   │       │   └── seasonal.types.ts                                    # Types: SeasonalConfigMode, SnowfallMode, CountdownDisplay...
│   │       ├── constants/
│   │       │   └── seasonal.constants.ts                                # SNOWMAN_WISHES, storage key, active window
│   │       ├── utils/
│   │       │   ├── seasonalCalendar.ts                                  # Pure functions: parse env, VN date, window check, countdown
│   │       │   └── snowPreferenceStorage.ts                             # Đọc/ghi localStorage bọc try/catch + validate
│   │       ├── context/
│   │       │   └── SeasonalThemeContext.tsx                             # SeasonalThemeProvider, useSeasonalTheme, dynamic favicon
│   │       └── components/
│   │           ├── index.ts                                             # Export toàn bộ component trang trí
│   │           ├── ChristmasRobotLogo.tsx                               # Inline SVG linh vật robot Noel
│   │           ├── SnowfallCanvas.tsx                                   # HTML5 Canvas 2D tuyết & hộp quà rơi
│   │           ├── SnowModeToggleButton.tsx                             # Nút ❄️ chuyển 3 chế độ trên Header
│   │           ├── ChristmasHeaderDecor.tsx                             # Dây đèn fairy-light, xe trượt tuyết & header snow canvas
│   │           ├── WinterCabinDioramaCard.tsx                           # Tiểu cảnh nhà gỗ đêm đông + ONLINE + đếm ngược
│   │           ├── FestiveGreetingBadge.tsx                             # Huy hiệu mùa lễ cạnh lời chào
│   │           ├── PeekingReindeerOverlay.tsx                           # Tuần lộc Rudolph ló đầu bám mép thẻ Tổng kết tháng
│   │           ├── SantaHatAccent.tsx                                   # Mũ Noel mini trên nút FloatingChatButton
│   │           ├── WavingSnowmanWidget.tsx                              # Người tuyết vẫy tay + bong bóng lời chúc luân phiên
│   │           ├── LoginWreathOverlay.tsx                               # Vòng nguyệt quế góc trên trái thẻ đăng nhập
│   │           └── LoginWinterCornerScene.tsx                           # Dải đồi tuyết, cây thông, quà & người tuyết trang Login
└── e2e/
    └── christmas-theme.spec.ts                                          # [NEW] Playwright E2E bao phủ US1–US5 & responsive
```

**Structure Decision**: Gom toàn bộ mã nguồn trang trí Giáng sinh vào một feature module độc lập `frontend/src/features/seasonal-theme/` tuân thủ đúng cấu trúc module của dự án (`frontend/src/features/*` và Nguyên tắc VIII). Năm file UI hiện hữu chỉ thêm các dòng import và điều kiện render mỏng để giữ sạch git diff, dễ kiểm thử cô lập và dễ bảo trì/mở rộng cho các mùa lễ sau (Tết Nguyên Đán, Trung Thu...).

---

## Complexity Tracking

Không có vi phạm Constitution nào cần giải trình.
