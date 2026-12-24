---
description: "Task list for feature 089-seasonal-theme-ocp"
---

# Tasks: Tái cấu trúc giao diện theo mùa hướng mở rộng (OCP Slot & Registry)

**Input**: Design documents from `/specs/089-seasonal-theme-ocp/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/seasonal-theme-contracts.md`, `quickstart.md`

**Organization**: Sắp xếp theo pha và User Story để triển khai tuần tự sạch sẽ và kiểm thử độc lập từng chặng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn tất)
- **[Story]**: Nhãn User Story (`[US1]`, `[US2]`, `[US3]`) chỉ dùng trong các pha User Story

---

## Phase 1: Setup & Hygiene (Khôi phục mặc định & dọn repo)

**Purpose**: Khắc phục ngay các vấn đề vệ sinh repo & tài nguyên mặc định từ review PR #50 (SC-004).

- [x] T001 [P] Khôi phục `<link rel="icon" type="image/jpeg" href="/logo.jpg" />` trong `frontend/index.html`
- [x] T002 [P] Sao chép `frontend/public/icons/default/icon-192x192.png` và `icon-512x512.png` đè lại `frontend/public/icons/icon-192x192.png` và `frontend/public/icons/icon-512x512.png`, rồi xóa thư mục `frontend/public/icons/default/` (giữ nguyên `frontend/public/logo-christmas.svg`)
- [x] T003 [P] Xóa dòng `@import "./features/seasonal-theme/seasonal-theme.css";` khỏi `frontend/src/index.css`
- [x] T004 [P] Cập nhật chú thích của `VITE_SEASONAL_THEME=auto` trong `.env.template` sang `# auto (calendar-driven by registered themes) | off (force off) | <theme_id> (e.g. christmas)`
- [x] T005 [P] Gỡ 3 ảnh PNG kiểm thử cũ bằng `git rm specs/074-christmas-ui-theme/screenshots/dashboard-desktop.png specs/074-christmas-ui-theme/screenshots/dashboard-mobile.png specs/074-christmas-ui-theme/screenshots/login-desktop.png`

---

## Phase 2: Foundational (Vỏ OCP lõi nạp sẵn — Blocking Prerequisites)

**Purpose**: Xây dựng các contract trung lập, tiện ích chung, registry nhẹ và context tách chuẩn `features/auth`.

- [x] T006 Tạo `frontend/src/features/seasonal-theme/types/seasonal.types.ts` định nghĩa đầy đủ các kiểu canonical theo `data-model.md`: `VietnamCalendarDate.year`, `VietnamCalendarDate.month`, `VietnamCalendarDate.day`, `AmbientEffectMode`, `SeasonalConfigValue`, `SeasonalFaviconConfig.href`, `SeasonalFaviconConfig.type`, `SeasonalBackdropProps`, `SeasonalBrandLogoProps`, `SeasonalFabCompanionProps`, `SeasonalThemeSlots`, `SeasonalThemeBundle.slots`, `SeasonalThemeDescriptor.id`, `SeasonalThemeDescriptor.name`, `SeasonalThemeDescriptor.priority`, `SeasonalThemeDescriptor.favicon`, `SeasonalThemeDescriptor.supportsAmbientEffect`, `SeasonalThemeDescriptor.isActive`, `SeasonalThemeDescriptor.loadBundle`, và `SeasonalThemeState` (gồm `configValue`, `activeTheme`, `activeSlots`, `isThemeBundleLoaded`, `calendarDate`, `effectMode`, `prefersReducedMotion`, `cycleEffectMode`, `setEffectMode`)
- [x] T007 [P] Tạo `frontend/src/features/seasonal-theme/constants/seasonal.constants.ts` chứa `EFFECT_MODE_STORAGE_KEY = 'dutai_seasonal_effect_mode'`, `LEGACY_SNOW_MODE_STORAGE_KEY = 'dutai_christmas_snow_mode'`, `DEFAULT_FAVICON_HREF = '/logo.jpg'`, `DEFAULT_FAVICON_TYPE = 'image/jpeg'`, `VALID_EFFECT_MODES`, `EFFECT_MODE_CYCLE`, `CALENDAR_REFRESH_INTERVAL_MS = 60_000`
- [x] T008 [P] Tạo `frontend/src/features/seasonal-theme/utils/vietnamCalendar.ts` xuất `getVietnamCalendarDate(now?: Date): VietnamCalendarDate` quy chiếu `Asia/Ho_Chi_Minh`
- [x] T009 [P] Tạo `frontend/src/features/seasonal-theme/utils/seasonalConfig.ts` xuất `parseSeasonalConfigValue(raw, themes)` và `readEnvSeasonalConfigValue(themes)` chuẩn hóa `SeasonalConfigValue` theo `data-model.md` (fallback `'auto'`)
- [x] T010 [P] Tạo `frontend/src/features/seasonal-theme/utils/effectPreferenceStorage.ts` xuất `readStoredEffectMode()` (đọc `dutai_seasonal_effect_mode` trước, fallback 1 chiều `dutai_christmas_snow_mode`) và `writeStoredEffectMode(mode)` (luôn ghi key mới, nuốt lỗi `localStorage`)
- [x] T011 Tạo `frontend/src/features/seasonal-theme/registry/seasonalThemes.ts` xuất `SEASONAL_THEMES` (tạm để `[]` ở Pha 2, Pha 3 sẽ đăng ký `christmasThemeDescriptor`) và `resolveActiveTheme(configValue, date, themes = SEASONAL_THEMES)` phân giải theo `SeasonalThemeDescriptor.priority` cao nhất (hòa thì ưu tiên phần tử đứng trước)
- [x] T012 Tạo `frontend/src/features/seasonal-theme/context/seasonalThemeContextState.ts` xuất `SeasonalThemeContext` và `useSeasonalTheme()` (fail-fast throw nếu ngoài Provider, theo pattern `frontend/src/features/auth/context/authContextState.ts`)
- [x] T013 Tạo `frontend/src/features/seasonal-theme/context/SeasonalThemeContext.tsx` chỉ export `SeasonalThemeProvider`: quản lý `calendarDate` (refresh 60s + `visibilitychange`), `prefersReducedMotion`, `effectMode` (`cycleEffectMode`, `setEffectMode`), dynamic favicon sync, và `themeBundleCache` suy ra đồng bộ khi render (chỉ `setState` trong callback async `.then()` với `let cancelled = false`, bắt lỗi bằng `console.warn` giữ `activeSlots = null`, zero `eslint-disable`)

**Checkpoint**: Vỏ OCP lõi hoàn tất, sẵn sàng cắm gói chủ đề đầu tiên và các slot.

---

## Phase 3: User Story 1 & 2 — Gói chủ đề Giáng sinh (`themes/christmas/`) & Lazy Bundle

**Goal**: Đóng gói toàn bộ logic, CSS và 13 component Noel vào `themes/christmas/` để Vite tách thành 1 chunk JS + 1 chunk CSS riêng, đăng ký vào `SEASONAL_THEMES`.

**Independent Test**: `themes/christmas/descriptor.ts` không static-import `bundle.ts`, component hay CSS; `registry/seasonalThemes.ts` chỉ import `descriptor.ts`.

- [x] T014 [P] [US2] Tạo `frontend/src/features/seasonal-theme/themes/christmas/constants.ts` chứa hằng số riêng Noel (`CHRISTMAS_THEME_ID`, `CHRISTMAS_FAVICON_HREF`, `CHRISTMAS_FAVICON_TYPE`, `CHRISTMAS_WINDOW_*`, `SNOWMAN_WISHES`) và kiểu nội bộ `CountdownPhase`, `CountdownDisplay`, `SnowmanWishItem` theo mục 9 `data-model.md`
- [x] T015 [P] [US2] Tạo `frontend/src/features/seasonal-theme/themes/christmas/calendar.ts` chứa `isInChristmasWindow(date)` và `getChristmasCountdown(date)` theo `VietnamCalendarDate`
- [x] T016 [P] [US2] Chuyển nội dung `frontend/src/features/seasonal-theme/seasonal-theme.css` sang `frontend/src/features/seasonal-theme/themes/christmas/christmas.css`
- [x] T017 [P] [US2] Chuyển các component Noel thuần vào `frontend/src/features/seasonal-theme/themes/christmas/components/`: `ChristmasRobotLogo.tsx`, `SnowfallCanvas.tsx`, `SantaHatAccent.tsx`, `WavingSnowmanWidget.tsx`, `LoginWreathOverlay.tsx`, `LoginWinterCornerScene.tsx` (cập nhật đường dẫn import nội bộ)
- [x] T018 [P] [US2] Tạo `frontend/src/features/seasonal-theme/themes/christmas/components/ChristmasBrandLogo.tsx` nhận `SeasonalBrandLogoProps` (`variant: 'header' | 'login'`), tự bọc wrapper hộp trắng `w-10 h-10` cho `'header'` và vòng tròn trắng `w-24 h-24` cho `'login'` quanh `ChristmasRobotLogo`
- [x] T019 [P] [US2] Tạo `frontend/src/features/seasonal-theme/themes/christmas/components/LoginChristmasBadge.tsx` tách nguyên bản pill `"Merry Christmas · DUT AI Club"` từ `LoginPage.tsx`
- [x] T020 [P] [US2] Tạo `frontend/src/features/seasonal-theme/themes/christmas/components/PeekingReindeerOverlay.tsx` dạng overlay thuần (không nhận `children`, để `SeasonalCardDecorator` render dạng sibling tránh remount `monthSummaryCard`)
- [x] T021 [US2] Tạo/cập nhật các component phụ thuộc context trong `frontend/src/features/seasonal-theme/themes/christmas/components/`: `SnowModeToggleButton.tsx` (dùng `effectMode`, `cycleEffectMode`), `ChristmasHeaderDecor.tsx` (dùng `effectMode === 'header'`), `WinterCabinDioramaCard.tsx` (dùng `calendarDate` + `getChristmasCountdown`), `FestiveGreetingBadge.tsx` (đọc `calendarDate.year` từ `useSeasonalTheme()` thay vì gọi trực tiếp `getVietnamCalendarDate()`)
- [x] T022 [US1] Tạo `frontend/src/features/seasonal-theme/themes/christmas/bundle.ts` thực hiện side-effect `import './christmas.css';` ở dòng đầu và `export default` object `SeasonalThemeBundle` ánh xạ đủ 12 slot + `cardDecoratorWrapperClassName: 'relative mt-6 lg:mt-0'` theo `data-model.md` và `contracts/seasonal-theme-contracts.md`
- [x] T023 [US1] Tạo `frontend/src/features/seasonal-theme/themes/christmas/descriptor.ts` (eager-safe, KHÔNG import `bundle.ts`, component hay CSS) khai báo `christmasThemeDescriptor` (`id: 'christmas'`, `name: 'Giáng sinh'`, `priority: 100`, `favicon`, `supportsAmbientEffect: true`, `isActive: isInChristmasWindow`, `loadBundle: () => import('./bundle').then((mod) => mod.default)`)
- [x] T024 [US1] Đăng ký `christmasThemeDescriptor` vào mảng `SEASONAL_THEMES` trong `frontend/src/features/seasonal-theme/registry/seasonalThemes.ts`

**Checkpoint**: Plugin Giáng sinh đã hoàn chỉnh và được đăng ký trong Registry.

---

## Phase 4: User Story 1 & 2 — 12 Slot trung lập, Barrel chuẩn & Tách rời 6 file Core

**Goal**: Tạo 12 slot component trung lập, viết lại `index.ts` không chứa symbol Noel, cập nhật 6 file core đóng hoàn toàn với mọi mùa lễ, và xóa các file cũ dư thừa.

**Independent Test**: `npm run lint && npm run build` pass, main bundle `dist/assets/index-*.{js,css}` sạch bóng code/CSS Noel, 6 file core không có tham chiếu đặc thù Noel.

- [x] T025 [P] [US1] Tạo 12 slot component trong `frontend/src/features/seasonal-theme/slots/` theo đúng bảng hợp đồng `contracts/seasonal-theme-contracts.md`: `SeasonalBackdrop.tsx`, `SeasonalHeaderDecor.tsx`, `SeasonalBrandLogo.tsx`, `SeasonalEffectToggle.tsx`, `SeasonalSidebarCard.tsx`, `SeasonalGreetingBadge.tsx`, `SeasonalCardDecorator.tsx`, `SeasonalLoginScene.tsx`, `SeasonalLoginCardOverlay.tsx`, `SeasonalLoginBadge.tsx`, `SeasonalFabCompanion.tsx`, `SeasonalFabAccent.tsx` và barrel `slots/index.ts`
- [x] T026 [US1] Viết lại `frontend/src/features/seasonal-theme/index.ts` chỉ export các symbol trung lập theo mục 1 `contracts/seasonal-theme-contracts.md` (zero `Christmas*` / `Snow*` / `Winter*` exports)
- [x] T027 [P] [US1] Cập nhật `frontend/src/App.tsx`: bỏ `SnowfallCanvas` & `useSeasonalTheme()`, chỉ dùng `<SeasonalBackdrop disabled={isRobotRoute} />`
- [x] T028 [P] [US1] Cập nhật `frontend/src/components/MainLayout/Header.tsx`: bỏ `useSeasonalTheme()` & mọi component Noel, thay bằng `<SeasonalHeaderDecor />`, `<SeasonalBrandLogo variant="header" fallback={...} />`, `<SeasonalEffectToggle />`
- [x] T029 [P] [US1] Cập nhật `frontend/src/pages/DashboardPage.tsx`: bỏ `useSeasonalTheme()` & `WinterCabinDioramaCard`, thay bằng `<SeasonalSidebarCard fallback={...} />`
- [x] T030 [P] [US1] Cập nhật `frontend/src/pages/HomePage.tsx`: bỏ `useSeasonalTheme()` & component Noel, thay bằng `<SeasonalGreetingBadge />` và `<SeasonalCardDecorator>{monthSummaryCard}</SeasonalCardDecorator>`
- [x] T031 [P] [US1] Cập nhật `frontend/src/features/auth/pages/LoginPage.tsx`: bỏ `useSeasonalTheme()`, component Noel & pill chữ cứng, thay bằng `<SeasonalLoginScene />`, `<SeasonalLoginCardOverlay />`, `<SeasonalBrandLogo variant="login" fallback={...} />`, `<SeasonalLoginBadge />` (giữ nguyên logic API hiện tại, không drive-by edits)
- [x] T032 [P] [US1] Cập nhật `frontend/src/features/chatbot/components/FloatingChatButton.tsx`: bỏ `useSeasonalTheme()` & component Noel, thay bằng `<SeasonalFabCompanion chatOpen={isOpen} />` và `<SeasonalFabAccent hidden={isOpen} />`
- [x] T033 [US1] Xóa các file cũ ở root `seasonal-theme/`: `frontend/src/features/seasonal-theme/seasonal-theme.css`, toàn bộ `frontend/src/features/seasonal-theme/components/`, `frontend/src/features/seasonal-theme/utils/seasonalCalendar.ts`, `frontend/src/features/seasonal-theme/utils/snowPreferenceStorage.ts`

**Checkpoint**: 6 file core đã hoàn toàn đóng (closed for modification), build production tách riêng chunk JS + CSS cho mùa Noel.

---

## Phase 5: User Story 3 — E2E Tests & Xác minh toàn diện

**Goal**: Xác minh tự động toàn bộ kịch bản trong mùa, ngoài mùa (0 request `/themes/christmas/`), tương thích ngược `localStorage`, tách chunk production và chất lượng mã.

- [x] T034 [US3] Cập nhật `frontend/e2e/christmas-theme.spec.ts`: đổi khóa chính sang `dutai_seasonal_effect_mode`; giữ nguyên toàn bộ 13 kịch bản hiện có; thêm test **tương thích ngược** (đặt sẵn `dutai_christmas_snow_mode = 'header'` → app đọc `'header'`, bấm toggle ghi sang `dutai_seasonal_effect_mode`); thêm test **ngoài mùa** (`2026-06-15`) xác nhận 0 network request khớp `/themes/christmas/` hoặc `christmas.css`, 0 DOM Noel, `<link rel="icon">` giữ `/logo.jpg`
- [x] T035 [US3] Chạy toàn bộ bước kiểm chứng trong `specs/089-seasonal-theme-ocp/quickstart.md`: `cd frontend && npm run lint && npm run build`, kiểm tra tách chunk `frontend/dist/assets/`, grep zero `eslint-disable` & zero rò rỉ tên Noel ở 6 file core + `index.ts`, xác nhận `public/icons/default/` & `specs/074-christmas-ui-theme/screenshots/` đã bị gỡ, và chạy Playwright E2E pass 100%

---

## Dependencies & Execution Order

- **Phase 1 (Setup & Hygiene)**: chạy ngay, các task đều song song `[P]`.
- **Phase 2 (Foundational)**: chạy song song được T007–T010 sau T006; T011–T013 sau T006–T010.
- **Phase 3 (Christmas Plugin)**: phụ thuộc Phase 2. T014–T020 song song, T021 → T022 → T023 → T024.
- **Phase 4 (Slots & Core Decoupling)**: phụ thuộc Phase 3. T025 → T026 → T027–T032 (song song) → T033.
- **Phase 5 (E2E & Verification)**: phụ thuộc Phase 4. T034 → T035.

## Implementation Strategy

Triển khai theo 4 batch subagent tuần tự:
1. **Batch 1**: Phase 1 + Phase 2 (T001–T013)
2. **Batch 2**: Phase 3 (T014–T024)
3. **Batch 3**: Phase 4 (T025–T033) + `npm run lint && npm run build` & kiểm tra chunk
4. **Batch 4**: Phase 5 (T034–T035) + Playwright E2E
Cuối cùng chạy Final Whole-Branch Review (`Model: "pro"`) và mở PR vào `main` khi mọi cổng đều xanh.
