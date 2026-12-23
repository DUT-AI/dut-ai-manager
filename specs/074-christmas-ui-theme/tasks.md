---
description: "Task list for 074-christmas-ui-theme implementation"
---

# Tasks: Trang Trí Giao Diện Giáng Sinh Phong Cách Thị Trấn Bắc Cực (Web & PWA)

**Input**: Design documents from `/specs/074-christmas-ui-theme/`

**Prerequisites**: `plan.md` (required), `spec.md` (required), `research.md`, `data-model.md`, `contracts/ui-contracts.md`, `quickstart.md`

**Tests**: Chỉ bổ sung kiểm thử E2E Playwright (`frontend/e2e/christmas-theme.spec.ts`) tại Phase 7 để xác thực end-to-end theo `quickstart.md`.

**Organization**: Các nhiệm vụ được nhóm theo từng User Story (`US1`–`US5`) để hỗ trợ triển khai và kiểm thử độc lập từng phần.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn tất)
- **[Story]**: Nhãn User Story tương ứng (`[US1]`, `[US2]`, `[US3]`, `[US4]`, `[US5]`)
- Mọi task đều chỉ rõ đường dẫn file chính xác

## Path Conventions

- **Web/PWA Frontend**: `frontend/src/`, `frontend/public/`, `frontend/e2e/`
- **Root Config**: `.env.template`
- Không chỉnh sửa `backend/` và `zalo-mini-app/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Khởi tạo cấu trúc module `seasonal-theme`, biến môi trường mẫu và stylesheet keyframes dùng chung.

- [x] T001 Tạo cấu trúc thư mục module `frontend/src/features/seasonal-theme/` gồm `types/`, `constants/`, `utils/`, `context/`, `components/` theo `specs/074-christmas-ui-theme/plan.md`
- [x] T002 [P] Khai báo biến cấu hình `VITE_SEASONAL_THEME=auto` kèm chú thích 3 giá trị hợp lệ (`auto | christmas | off`) trong `.env.template`
- [x] T003 [P] Tạo stylesheet keyframes `frontend/src/features/seasonal-theme/seasonal-theme.css` (`fairy-breathe`, `sleigh-glide`, `smoke-rise`, `snowman-wave`, `rudolph-glow`, `twinkle` kèm `@media (prefers-reduced-motion: reduce)`) và import vào `frontend/src/index.css`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Nền tảng kiểu tĩnh, hằng số, hàm lịch Việt Nam, lưu trữ tùy chọn cá nhân và Context Provider mà mọi User Story đều phụ thuộc.

**⚠️ CRITICAL**: Cần hoàn thành toàn bộ Phase 2 trước khi bắt đầu các User Story.

- [x] T004 [P] Định nghĩa các kiểu TypeScript tĩnh trong `frontend/src/features/seasonal-theme/types/seasonal.types.ts` theo `data-model.md` cho `SeasonalConfigMode`, `SnowfallMode`, `CountdownPhase`, `VietnamCalendarDate` (`VietnamCalendarDate.year`, `VietnamCalendarDate.month`, `VietnamCalendarDate.day`), `CountdownDisplay` (`CountdownDisplay.phase`, `CountdownDisplay.label`, `CountdownDisplay.daysRemaining`), `SnowmanWishItem` (`SnowmanWishItem.id`, `SnowmanWishItem.text`) và `SeasonalThemeState` (`SeasonalThemeState.configMode`, `SeasonalThemeState.isChristmasActive`, `SeasonalThemeState.snowMode`, `SeasonalThemeState.prefersReducedMotion`, `SeasonalThemeState.countdown`, `SeasonalThemeState.cycleSnowMode`, `SeasonalThemeState.setSnowMode`)
- [x] T005 [P] Định nghĩa hằng số mùa lễ trong `frontend/src/features/seasonal-theme/constants/seasonal.constants.ts` gồm khóa lưu trữ theo `data-model.md` (`LocalStoragePersistenceSchema`: `dutai_christmas_snow_mode`), khung ngày áp dụng `01/12`–`02/01`, và danh sách lời chúc `SNOWMAN_WISHES` tuân thủ `data-model.md` (`SnowmanWishItem.id`, `SnowmanWishItem.text`)
- [x] T006 [P] Cài đặt các hàm thuần túy xử lý lịch Việt Nam (`Asia/Ho_Chi_Minh`) trong `frontend/src/features/seasonal-theme/utils/seasonalCalendar.ts`: `parseSeasonalConfigMode` (theo `data-model.md` `SeasonalThemeState.configMode`), `getVietnamCalendarDate` (`VietnamCalendarDate.year`, `VietnamCalendarDate.month`, `VietnamCalendarDate.day`), `isInChristmasWindow`, `resolveChristmasActive` (`SeasonalThemeState.isChristmasActive`) và `getChristmasCountdown` (`CountdownDisplay.phase`, `CountdownDisplay.label`, `CountdownDisplay.daysRemaining`)
- [x] T007 [P] Cài đặt bộ đọc/ghi `localStorage` an toàn trong `frontend/src/features/seasonal-theme/utils/snowPreferenceStorage.ts` tuân thủ `data-model.md` (`LocalStoragePersistenceSchema` và validation nghiêm ngặt cho `SeasonalThemeState.snowMode`), bọc `try/catch` cho trình duyệt riêng tư/chặn storage
- [x] T008 Cài đặt `SeasonalThemeProvider` và `useSeasonalTheme()` (fail-fast ném lỗi nếu gọi ngoài Provider) trong `frontend/src/features/seasonal-theme/context/SeasonalThemeContext.tsx`, quản lý `SeasonalThemeState.prefersReducedMotion`, `SeasonalThemeState.cycleSnowMode`, `SeasonalThemeState.setSnowMode`, `SeasonalThemeState.countdown` theo `data-model.md` và cập nhật động `<link rel="icon">` giữa `/logo-christmas.svg` và `/logo.jpg` theo `contracts/ui-contracts.md` (phụ thuộc T004–T007)

**Checkpoint**: Nền tảng Context, lịch Việt Nam, storage và dynamic favicon đã sẵn sàng.

---

## Phase 3: User Story 1 - Nhận Diện Thương Hiệu Giáng Sinh Đồng Bộ Trên Web Và Ứng Dụng Cài Đặt PWA (Priority: P1) 🎯 MVP

**Goal**: Hiển thị đồng bộ biểu tượng linh vật robot DUT AI đội mũ ông già Noel đỏ & quàng khăn đỏ trên tab trình duyệt, icon ứng dụng PWA, thanh tiêu đề Header và logo tròn trang đăng nhập khi chủ đề Giáng sinh đang bật.

**Independent Test**: Bật `VITE_SEASONAL_THEME=christmas`, mở `/login` và `/dashboard` để kiểm tra favicon `/logo-christmas.svg`, logo Header, logo tròn Login và đối chiếu ảnh `frontend/public/icons/icon-192x192.png`, `icon-512x512.png`.

### Implementation for User Story 1

- [x] T009 [P] [US1] Sao lưu biểu tượng PWA gốc sang `frontend/public/icons/default/icon-192x192.png` và `frontend/public/icons/default/icon-512x512.png` theo `contracts/ui-contracts.md`
- [x] T010 [P] [US1] Tạo component Inline SVG `ChristmasRobotLogo` trong `frontend/src/features/seasonal-theme/components/ChristmasRobotLogo.tsx` (giữ dáng linh vật robot `#0a2e6c`, thêm mũ ông già Noel đỏ & khăn đỏ, `aria-label` phù hợp)
- [x] T011 [P] [US1] Tạo favicon vector `frontend/public/logo-christmas.svg` và cập nhật thẻ `<link rel="icon">` trong `frontend/index.html` theo `contracts/ui-contracts.md`
- [x] T012 [P] [US1] Xuất ảnh PNG biểu tượng PWA Robot Noel kích thước 192×192 và 512×512 (đảm bảo maskable safe zone) ghi vào `frontend/public/icons/icon-192x192.png` và `frontend/public/icons/icon-512x512.png` (sau khi hoàn tất sao lưu T009)
- [x] T013 [US1] Khởi tạo barrel exports `frontend/src/features/seasonal-theme/components/index.ts` và `frontend/src/features/seasonal-theme/index.ts`, sau đó bọc `SeasonalThemeProvider` quanh `AppContent` trong `frontend/src/App.tsx` (phụ thuộc T008, T010)
- [x] T014 [US1] Tích hợp `ChristmasRobotLogo` (hiển thị có điều kiện theo `data-model.md` `SeasonalThemeState.isChristmasActive`) vào `frontend/src/components/MainLayout/Header.tsx` và `frontend/src/features/auth/pages/LoginPage.tsx` (phụ thuộc T013)

**Checkpoint**: User Story 1 hoàn chỉnh và có thể kiểm thử độc lập như MVP tối thiểu.

---

## Phase 4: User Story 2 - Thanh Tiêu Đề Đêm Đông Và Quyền Chủ Động Điều Khiển Hiệu Ứng Tuyết Rơi (Priority: P1)

**Goal**: Bổ sung dây đèn thở dịu, xe trượt tuyết cùng hai tuần lộc lướt ngang thanh tiêu đề nền tối, lớp hiệu ứng tuyết & hộp quà rơi nhẹ không cản thao tác, và nút bông tuyết `❄️` cho phép thành viên chuyển luân phiên `full → header → off → full` có ghi nhớ.

**Independent Test**: Mở `/dashboard`, kiểm tra dây đèn và xe trượt tuyết trên Header, bấm nút `❄️` qua đủ 3 chế độ, tải lại trang kiểm tra ghi nhớ, đồng thời bấm nút/cuộn/nhập liệu khi tuyết đang rơi.

### Implementation for User Story 2

- [x] T015 [P] [US2] Tạo component `SnowfallCanvas` trong `frontend/src/features/seasonal-theme/components/SnowfallCanvas.tsx` (HTML5 `<canvas>` 2D hỗ trợ `variant="full" | "header"`, `pointer-events-none`, DPR tối đa `2`, màu tuyết thích ứng theo độ cao nền tối/sáng, ~15% hộp quà nhỏ ở `full`, tự tạm dừng `requestAnimationFrame` khi `document.hidden`)
- [x] T016 [P] [US2] Tạo component `SnowModeToggleButton` trong `frontend/src/features/seasonal-theme/components/SnowModeToggleButton.tsx` (nút ❄️ có Tooltip tiếng Việt, `aria-label` động, `aria-pressed`, đọc `SeasonalThemeState.snowMode` và gọi `SeasonalThemeState.cycleSnowMode` theo `data-model.md`)
- [x] T017 [P] [US2] Tạo component `ChristmasHeaderDecor` trong `frontend/src/features/seasonal-theme/components/ChristmasHeaderDecor.tsx` (dây đèn fairy-light thở dịu dọc mép dưới, hình bóng xe trượt tuyết cùng 2 tuần lộc `hidden sm:block`, và gắn `<SnowfallCanvas variant="header" />` khi `data-model.md` `SeasonalThemeState.snowMode === 'header'`)
- [x] T018 [US2] Gắn `<SnowfallCanvas variant="full" />` (chỉ kích hoạt khi `SeasonalThemeState.isChristmasActive && SeasonalThemeState.snowMode === 'full'` theo `data-model.md` và không nằm trên tuyến `/dashboard/robot*`) trong `frontend/src/App.tsx` (phụ thuộc T015)
- [x] T019 [US2] Tích hợp `ChristmasHeaderDecor` và `SnowModeToggleButton` vào `frontend/src/components/MainLayout/Header.tsx` (phụ thuộc T016, T017)

**Checkpoint**: User Story 1 & 2 đều hoạt động độc lập, trọn vẹn trải nghiệm Header đêm đông và điều khiển tuyết rơi.

---

## Phase 5: User Story 3 - Thẻ Tiểu Cảnh Nhà Gỗ Mùa Đông Và Đếm Ngược Giáng Sinh Tại Đáy Thanh Điều Hướng (Priority: P2)

**Goal**: Nâng cấp hộp trạng thái `ONLINE` ở đáy Sidebar (cả desktop `Sider` và mobile `Drawer`) thành thẻ tiểu cảnh nhà gỗ đêm đông kèm dòng đếm ngược Giáng sinh tự động theo lịch Việt Nam (`UTC+7`).

**Independent Test**: Mở `/dashboard` trên desktop (`1280px`) và mở ngăn kéo menu trên mobile (`375px`), giả lập 4 mốc ngày `23/12`, `24/12`, `25/12`, `28/12` (giờ VN) để xác minh nội dung đếm ngược không bao giờ hiển thị số âm.

### Implementation for User Story 3

- [x] T020 [P] [US3] Tạo component `WinterCabinDioramaCard` trong `frontend/src/features/seasonal-theme/components/WinterCabinDioramaCard.tsx` (tiểu cảnh Inline SVG trời đêm sao lấp lánh, trăng khuyết, nhà gỗ sáng đèn có khói mảnh, 2 cây thông, đồi tuyết, `ChristmasRobotLogo`, giữ chỉ báo `ONLINE` và đọc `CountdownDisplay.label` từ `SeasonalThemeState.countdown` theo `data-model.md`)
- [x] T021 [US3] Tích hợp `WinterCabinDioramaCard` vào `SidebarContent` trong `frontend/src/pages/DashboardPage.tsx` (hiển thị đồng bộ trên cả `Sider` máy tính và `Drawer` di động khi `SeasonalThemeState.isChristmasActive === true` theo `data-model.md`; phụ thuộc T020)

**Checkpoint**: Thẻ tiểu cảnh nhà gỗ và đếm ngược Giáng sinh hoạt động độc lập ở cả desktop lẫn mobile.

---

## Phase 6: User Story 4 - Các Nhân Vật Giáng Sinh Tương Tác Nhẹ Ở Góc Trang Tổng Quan Và Trang Đăng Nhập (Priority: P2)

**Goal**: Bổ sung các nhân vật Giáng sinh hài hòa ở góc trống trên `HomePage` (huy hiệu mùa lễ, tuần lộc Rudolph ló đầu bám mép thẻ `MonthSummaryCard`), `FloatingChatButton` (mũ Noel nhỏ + chú người tuyết vẫy tay có bong bóng lời chúc luân phiên) và `LoginPage` (vòng nguyệt quế + huy hiệu chúc + dải đồi tuyết góc dưới bên phải).

**Independent Test**: Kiểm tra trực quan trên `HomePage` (hover mũi Rudolph, bấm người tuyết luân phiên lời chúc rồi mở khung chat để xác nhận bong bóng tự ẩn) và `LoginPage` trên cả màn hình máy tính (`1280px`) lẫn điện thoại (`375px`).

### Implementation for User Story 4

- [x] T022 [P] [US4] Tạo component `FestiveGreetingBadge` trong `frontend/src/features/seasonal-theme/components/FestiveGreetingBadge.tsx` (huy hiệu mùa lễ gọn nhẹ đặt cạnh lời chào trên `HomePage`)
- [x] T023 [P] [US4] Tạo component `PeekingReindeerOverlay` trong `frontend/src/features/seasonal-theme/components/PeekingReindeerOverlay.tsx` (tuần lộc Rudolph ló đầu bám mép trên bên phải thẻ, mũi đỏ phát sáng dịu khi hover, không che nội dung thẻ)
- [x] T024 [P] [US4] Tạo component `SantaHatAccent` trong `frontend/src/features/seasonal-theme/components/SantaHatAccent.tsx` (mũ ông già Noel Inline SVG nhỏ đội nghiêng góc trên nút `FloatingChatButton`)
- [x] T025 [P] [US4] Tạo component `WavingSnowmanWidget` trong `frontend/src/features/seasonal-theme/components/WavingSnowmanWidget.tsx` (chú người tuyết vẫy tay có `<button>` nhún nhẹ, bong bóng thoại `role="status"` luân phiên `SNOWMAN_WISHES` với `SnowmanWishItem.id` và `SnowmanWishItem.text` theo `data-model.md`, tự ẩn bong bóng khi prop `chatOpen === true`)
- [x] T026 [P] [US4] Tạo `LoginWreathOverlay` trong `frontend/src/features/seasonal-theme/components/LoginWreathOverlay.tsx` và `LoginWinterCornerScene` (`hidden md:block`) trong `frontend/src/features/seasonal-theme/components/LoginWinterCornerScene.tsx`
- [x] T027 [US4] Tích hợp `FestiveGreetingBadge` cạnh lời chào `<h1>` và bọc `MonthSummaryCard` bằng `PeekingReindeerOverlay` trong `frontend/src/pages/HomePage.tsx` (phụ thuộc T022, T023)
- [x] T028 [US4] Tích hợp `SantaHatAccent` và `WavingSnowmanWidget` (truyền `chatOpen={isOpen}`) vào `frontend/src/features/chatbot/components/FloatingChatButton.tsx` (phụ thuộc T024, T025)
- [x] T029 [US4] Tích hợp `LoginWreathOverlay`, huy hiệu chúc mùa lễ và `LoginWinterCornerScene` (`hidden md:block`) vào `frontend/src/features/auth/pages/LoginPage.tsx` (phụ thuộc T026)

**Checkpoint**: Toàn bộ nhân vật và tương tác 4 góc trên Trang Tổng quan, nút Chat và Trang Đăng nhập hoàn chỉnh.

---

## Phase 7: User Story 5 - Vòng Đời Kích Hoạt Tự Động Theo Mùa Lễ Và Hoàn Nguyên Nguyên Bản (Priority: P3)

**Goal**: Đảm bảo tuyến chuyên dụng `/dashboard/robot/*` miễn trừ hoàn toàn trang trí lễ hội, hoàn nguyên sạch sẽ về giao diện nguyên bản khi `VITE_SEASONAL_THEME=off` hoặc ngoài khung `01/12`–`02/01`, và có bộ kiểm thử Playwright E2E tự động bao phủ cả 5 User Stories.

**Independent Test**: Kiểm chứng cả 3 chế độ `VITE_SEASONAL_THEME` (`auto` trong/ngoài mùa lễ, `christmas`, `off`), truy cập `/dashboard/robot` và chạy `npx playwright test e2e/christmas-theme.spec.ts`.

### Implementation for User Story 5

- [x] T030 [US5] Rà soát và hoàn thiện cơ chế miễn trừ tuyến `/dashboard/robot/*` cùng hành vi hoàn nguyên nguyên bản (DOM gốc và `<link rel="icon">` trả về `/logo.jpg` khi `SeasonalThemeState.isChristmasActive === false` theo `data-model.md`) trong `frontend/src/App.tsx` và `frontend/src/pages/DashboardPage.tsx`
- [x] T031 [US5] Hoàn thiện barrel exports đầy đủ và sạch sẽ (không alias dư thừa theo Nguyên tắc X) tại `frontend/src/features/seasonal-theme/components/index.ts` và `frontend/src/features/seasonal-theme/index.ts`
- [x] T032 [US5] Tạo bộ kiểm thử Playwright E2E `frontend/e2e/christmas-theme.spec.ts` bao phủ US1–US5 (logo/favicon động, chu kỳ 3 chế độ tuyết & persistence, 4 mốc ngày đếm ngược giờ VN qua `page.clock`, tương tác người tuyết & tự ẩn khi mở khung chat, `prefers-reduced-motion`, responsive `375px`/`768px`/`1280px` không tràn ngang, và miễn trừ `/dashboard/robot`)

**Checkpoint**: Toàn bộ 5 User Stories đều có thể kiểm chứng độc lập và tự động hóa E2E.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Kiểm định chất lượng cuối cùng về Accessibility, Responsive, ESLint, TypeScript build và xác thực theo `quickstart.md`.

- [x] T033 [P] Rà soát Accessibility (`aria-label`, `aria-hidden="true"`, `aria-pressed`, `role="status"`) và responsive trên toàn bộ component trong `frontend/src/features/seasonal-theme/components/`
- [x] T034 Chạy kiểm tra chất lượng và build production bắt buộc (`cd frontend && npm run lint && npm run build`) và khắc phục mọi lỗi ESLint/TypeScript phát sinh
- [x] T035 Thực hiện xác thực đầy đủ 10 kịch bản end-to-end trong `specs/074-christmas-ui-theme/quickstart.md` (bao gồm chạy `cd frontend && npx playwright test e2e/christmas-theme.spec.ts`)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Không phụ thuộc — có thể bắt đầu ngay.
- **Foundational (Phase 2)**: Phụ thuộc Phase 1 — **chặn** toàn bộ các User Story (`US1`–`US5`).
- **User Stories (Phase 3–7)**: Tất cả đều phụ thuộc Phase 2 hoàn tất; có thể làm tuần tự theo thứ tự ưu tiên (`P1 → P2 → P3`) hoặc song song theo nhóm.
- **Polish (Phase 8)**: Phụ thuộc các User Story mong muốn đã hoàn tất.

### User Story Dependencies

- **US1 (P1)**: Phụ thuộc Phase 2 — Độc lập hoàn toàn (phù hợp làm MVP).
- **US2 (P1)**: Phụ thuộc Phase 2 (gắn cùng `App.tsx` và `Header.tsx` nên nên làm ngay sau `T013`–`T014` của US1 để tránh xung đột sửa file).
- **US3 (P2)**: Phụ thuộc Phase 2 và tái sử dụng `ChristmasRobotLogo` (`T010` của US1).
- **US4 (P2)**: Phụ thuộc Phase 2; các component `T022`–`T026` chạy song song hoàn toàn độc lập, sau đó mới gắn vào `HomePage.tsx` (`T027`), `FloatingChatButton.tsx` (`T028`), `LoginPage.tsx` (`T029`).
- **US5 (P3)**: Phụ thuộc US1–US4 để hoàn thiện export, rà soát miễn trừ/hoàn nguyên và chạy E2E bao phủ toàn bộ tính năng.

### Within Each User Story

- Tạo component/assets độc lập (`[P]`) trước.
- Tích hợp vào các trang/component hiện hữu (`App.tsx`, `Header.tsx`, `DashboardPage.tsx`, `HomePage.tsx`, `FloatingChatButton.tsx`, `LoginPage.tsx`) sau.
- Kiểm tra độc lập story trước khi chuyển sang story kế tiếp.

### Parallel Opportunities

- **Phase 1**: `T002` và `T003` chạy song song sau `T001`.
- **Phase 2**: `T004`, `T005`, `T006`, `T007` chạy song song; `T008` chạy sau khi cả 4 hoàn tất.
- **Phase 3 (US1)**: `T009`, `T010`, `T011` chạy song song (`T012` chạy sau `T009`).
- **Phase 4 (US2)**: `T015`, `T016`, `T017` chạy song song.
- **Phase 6 (US4)**: `T022`, `T023`, `T024`, `T025`, `T026` chạy song song; `T027`, `T028`, `T029` cũng tác động trên 3 file khác nhau nên có thể chạy song song.

---

## Parallel Example: User Story 4

```bash
# Tạo đồng thời toàn bộ 6 component trang trí góc:
Task: "T022 [P] [US4] Tạo FestiveGreetingBadge trong frontend/src/features/seasonal-theme/components/FestiveGreetingBadge.tsx"
Task: "T023 [P] [US4] Tạo PeekingReindeerOverlay trong frontend/src/features/seasonal-theme/components/PeekingReindeerOverlay.tsx"
Task: "T024 [P] [US4] Tạo SantaHatAccent trong frontend/src/features/seasonal-theme/components/SantaHatAccent.tsx"
Task: "T025 [P] [US4] Tạo WavingSnowmanWidget trong frontend/src/features/seasonal-theme/components/WavingSnowmanWidget.tsx"
Task: "T026 [P] [US4] Tạo LoginWreathOverlay và LoginWinterCornerScene trong frontend/src/features/seasonal-theme/components/"

# Sau đó gắn đồng thời vào 3 màn hình độc lập:
Task: "T027 [US4] Tích hợp vào frontend/src/pages/HomePage.tsx"
Task: "T028 [US4] Tích hợp vào frontend/src/features/chatbot/components/FloatingChatButton.tsx"
Task: "T029 [US4] Tích hợp vào frontend/src/features/auth/pages/LoginPage.tsx"
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2)

1. Hoàn tất Phase 1 (Setup) + Phase 2 (Foundational).
2. Hoàn tất Phase 3 (`US1`: Logo Robot Noel + Favicon + PWA icons).
3. Hoàn tất Phase 4 (`US2`: Header đêm đông + Tuyết rơi + Nút ❄️).
4. **STOP & VALIDATE**: Kiểm tra độc lập trên trình duyệt và chạy `npm run lint && npm run build`.

### Incremental Delivery

1. Setup + Foundational → Nền tảng sẵn sàng.
2. Thêm `US1` → Nhận diện Noel đồng bộ trên Web & PWA (MVP tối thiểu).
3. Thêm `US2` → Trải nghiệm Header đêm đông & điều khiển tuyết rơi.
4. Thêm `US3` → Thẻ tiểu cảnh nhà gỗ + đếm ngược Noel tại đáy Sidebar.
5. Thêm `US4` → Đầy đủ nhân vật tương tác 4 góc (tuần lộc, người tuyết, vòng nguyệt quế, đồi tuyết).
6. Thêm `US5` + Polish → Miễn trừ `/dashboard/robot/*`, E2E Playwright và nghiệm thu `quickstart.md`.

---

## Notes

- Toàn bộ task `[P]` thao tác trên các file khác nhau, không tạo xung đột merge.
- Mọi task liên quan đến kiểu dữ liệu và trường có ràng buộc đều đã trích dẫn trực tiếp `data-model.md` và `Entity.field`.
- Luôn giữ các điểm tích hợp trong `App.tsx`, `Header.tsx`, `DashboardPage.tsx`, `HomePage.tsx`, `FloatingChatButton.tsx`, `LoginPage.tsx` mỏng nhất có thể để đảm bảo Nguyên tắc VIII & X.
- Không commit/push trực tiếp ngoài ý muốn; chạy `npm run lint && npm run build` sau khi hoàn thành từng nhóm lớn.
