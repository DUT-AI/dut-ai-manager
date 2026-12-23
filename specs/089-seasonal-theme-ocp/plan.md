# Implementation Plan: Tái cấu trúc giao diện theo mùa hướng mở rộng (OCP Slot & Registry)

**Branch**: `089-seasonal-theme-ocp` | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification tại `specs/089-seasonal-theme-ocp/spec.md` và thiết kế đã duyệt tại `docs/superpowers/specs/2026-12-24-seasonal-theme-ocp-design.md`.

## Summary

Tái cấu trúc module `frontend/src/features/seasonal-theme/` từ kiến trúc khóa cứng cho Giáng sinh sang kiến trúc **Metadata Registry nhẹ + 1 Lazy Bundle/mùa + 12 Slot Component định danh** (Phương án 1 đã được duyệt). Đồng thời xử lý trọn vẹn 5 điểm review từ PR #50: khôi phục favicon & icon PWA mặc định, lazy-load cả JS lẫn CSS theo mùa (0 byte ngoài mùa), tách `seasonalThemeContextState.ts` theo pattern `features/auth`, gỡ 3 file PNG screenshot khỏi HEAD, và giữ phạm vi sạch không drive-by edits.

## Technical Context

**Language/Version**: TypeScript ~5.x, React 19, HTML5/CSS3 (Tailwind CSS v4)  
**Primary Dependencies**: `react`, `antd`, `lucide-react`, Vite (Rollup dynamic `import()` code-splitting) — **không thêm dependency mới**  
**Storage**: `window.localStorage` (`dutai_seasonal_effect_mode`, fallback đọc `dutai_christmas_snow_mode`)  
**Testing**: Playwright E2E (`frontend/e2e/christmas-theme.spec.ts`), ESLint (`npm run lint`), TypeScript + Vite production build (`npm run build`)  
**Target Platform**: Web / PWA desktop & mobile (`frontend/`)  
**Project Type**: Frontend feature refactor trong monorepo (`dut-ai-manager`)  
**Performance Goals**: 0 byte JS/SVG/Canvas/CSS chủ đề tải ngoài mùa; 1 chunk JS + 1 chunk CSS khi vào mùa  
**Constraints**: Zero `eslint-disable` trong `features/seasonal-theme/`; tuân thủ `react-hooks/set-state-in-effect` & `react-refresh/only-export-components`; không sửa `backend/`, `zalo-mini-app/`, `playwright.config.ts`, hay drive-by edits  
**Scale/Scope**: ~30 file trong `frontend/src/features/seasonal-theme/`, 6 file core tích hợp, `index.html`, `index.css`, `.env.template`, `public/icons/`, 3 PNG trong `specs/074-christmas-ui-theme/screenshots/`, 1 file E2E

## Constitution Check

*Kiểm tra theo `.specify/memory/constitution.md` v2.0.0 (các nguyên tắc áp dụng cho Frontend):*

- **Principle VIII (Frontend Component Modularity & Single-Responsibility UI)**: ✅ ĐẠT — Mỗi slot là 1 file riêng trong `slots/`, mỗi thành phần Noel là 1 file riêng trong `themes/christmas/components/`, tách `LoginChristmasBadge.tsx` khỏi `LoginPage.tsx`, xuất qua barrel `index.ts`.
- **Principle X (Zero Redundant Backward Compatibility & Contextual Field Ownership)**: ⚠️ **GIẢI TRÌNH NGOẠI LỆ NHỎ (1 chỗ)** — Không giữ alias hàm/component/export nội bộ (`isChristmasActive`, `snowMode`, `Christmas*` không được re-export từ barrel). Duy nhất `effectPreferenceStorage.ts` có fallback đọc **chỉ 1 chiều** từ key `localStorage` cũ `dutai_christmas_snow_mode` sang `dutai_seasonal_effect_mode` để tránh làm mất lựa chọn đã lưu trên trình duyệt của người dùng cuối (di trú dữ liệu phía client, mọi thao tác ghi chỉ dùng key mới).
- **Principle XIII (Strict Type Safety)**: ✅ ĐẠT — TypeScript strict, không `any`, không `as unknown`, không `# type: ignore` / `eslint-disable`.
- **Principle XIV (No Fake Optionals & Fail-Fast Parameter Contracts)**: ✅ ĐẠT — `useSeasonalTheme()` throw khi gọi ngoài Provider; các thuộc tính bắt buộc trong `SeasonalThemeDescriptor` không đặt optional giả; chỉ các UI slot mà từng mùa có quyền bỏ trống trong `SeasonalThemeSlots` mới là optional.
- **Principle XV (Unified Client Networking)**: ✅ N/A — Feature thuần UI client-side, không gọi HTTP API.
- **Backend / Worker Principles (I–VII, IX, XI–XII, XVI–XX)**: ✅ N/A — Không thay đổi backend hay worker.

## Project Structure

### Documentation (this feature)

```text
specs/089-seasonal-theme-ocp/
├── spec.md                                 # Đặc tả chức năng & tiêu chí thành công
├── checklists/requirements.md              # Checklist kiểm định spec (16/16)
├── plan.md                                 # Kế hoạch triển khai (file này)
├── research.md                             # Quyết định kỹ thuật & lý do
├── data-model.md                           # Mô hình dữ liệu & ràng buộc field
├── contracts/seasonal-theme-contracts.md   # Hợp đồng 12 slot, registry, env & storage
├── quickstart.md                           # Hướng dẫn kiểm chứng end-to-end
└── tasks.md                                # Danh sách tác vụ theo pha (sinh bởi /speckit-tasks)
```

### Source Code (repository root)

```text
frontend/
├── index.html                              # Khôi phục favicon mặc định /logo.jpg (image/jpeg)
├── public/
│   ├── logo-christmas.svg                  # Giữ lại cho runtime favicon khi mùa Noel active
│   └── icons/
│       ├── icon-192x192.png                # Khôi phục từ icons/default/
│       └── icon-512x512.png                # Khôi phục từ icons/default/ (sau đó xóa icons/default/)
├── e2e/
│   └── christmas-theme.spec.ts             # Cập nhật storage key + legacy fallback + off-season check
└── src/
    ├── index.css                           # Xóa @import "./features/seasonal-theme/seasonal-theme.css"
    ├── App.tsx                             # Chỉ gọi <SeasonalBackdrop disabled={isRobotRoute} />
    ├── components/MainLayout/Header.tsx    # Chỉ gọi <SeasonalHeaderDecor />, <SeasonalBrandLogo />, <SeasonalEffectToggle />
    ├── pages/DashboardPage.tsx             # Chỉ gọi <SeasonalSidebarCard fallback={...} />
    ├── pages/HomePage.tsx                  # Chỉ gọi <SeasonalGreetingBadge />, <SeasonalCardDecorator>
    └── features/
        ├── auth/pages/LoginPage.tsx        # Chỉ gọi <SeasonalLoginScene />, <SeasonalLoginCardOverlay />, <SeasonalBrandLogo />, <SeasonalLoginBadge />
        ├── chatbot/components/FloatingChatButton.tsx  # Chỉ gọi <SeasonalFabCompanion />, <SeasonalFabAccent />
        └── seasonal-theme/
            ├── index.ts                    # Public barrel trung lập (KHÔNG export Christmas*)
            ├── types/seasonal.types.ts
            ├── constants/seasonal.constants.ts
            ├── utils/
            │   ├── vietnamCalendar.ts
            │   ├── seasonalConfig.ts
            │   └── effectPreferenceStorage.ts
            ├── registry/
            │   └── seasonalThemes.ts       # Eager metadata only — KHÔNG import bundle/component/CSS
            ├── context/
            │   ├── seasonalThemeContextState.ts
            │   └── SeasonalThemeContext.tsx
            ├── slots/
            │   ├── index.ts
            │   ├── SeasonalBackdrop.tsx
            │   ├── SeasonalHeaderDecor.tsx
            │   ├── SeasonalBrandLogo.tsx
            │   ├── SeasonalEffectToggle.tsx
            │   ├── SeasonalSidebarCard.tsx
            │   ├── SeasonalGreetingBadge.tsx
            │   ├── SeasonalCardDecorator.tsx
            │   ├── SeasonalLoginScene.tsx
            │   ├── SeasonalLoginCardOverlay.tsx
            │   ├── SeasonalLoginBadge.tsx
            │   ├── SeasonalFabCompanion.tsx
            │   └── SeasonalFabAccent.tsx
            └── themes/
                └── christmas/
                    ├── constants.ts
                    ├── calendar.ts
                    ├── christmas.css
                    ├── descriptor.ts
                    ├── bundle.ts           # Side-effect import './christmas.css' + export default bundle
                    └── components/
                        ├── ChristmasBrandLogo.tsx
                        ├── ChristmasRobotLogo.tsx
                        ├── SnowfallCanvas.tsx
                        ├── SnowModeToggleButton.tsx
                        ├── ChristmasHeaderDecor.tsx
                        ├── WinterCabinDioramaCard.tsx
                        ├── FestiveGreetingBadge.tsx
                        ├── PeekingReindeerOverlay.tsx
                        ├── SantaHatAccent.tsx
                        ├── WavingSnowmanWidget.tsx
                        ├── LoginWreathOverlay.tsx
                        ├── LoginWinterCornerScene.tsx
                        └── LoginChristmasBadge.tsx
```

**Removed files**:
- `frontend/public/icons/default/` (sau khi khôi phục ảnh gốc)
- `frontend/src/features/seasonal-theme/seasonal-theme.css` (chuyển sang `themes/christmas/christmas.css`)
- `frontend/src/features/seasonal-theme/components/*` (chuyển sang `themes/christmas/components/`)
- `frontend/src/features/seasonal-theme/utils/seasonalCalendar.ts` (tách thành `utils/vietnamCalendar.ts`, `utils/seasonalConfig.ts`, `themes/christmas/calendar.ts`)
- `frontend/src/features/seasonal-theme/utils/snowPreferenceStorage.ts` (thay bằng `utils/effectPreferenceStorage.ts`)
- `specs/074-christmas-ui-theme/screenshots/*.png` (3 file PNG cũ)

## Implementation Phases

1. **Phase 1 — Setup & Hygiene**: Khôi phục `index.html`, `public/icons/`, bỏ import CSS toàn cục ở `index.css`, cập nhật `.env.template`, `git rm` 3 file PNG cũ.
2. **Phase 2 — Foundational (Core OCP Shell)**: Tạo `types/`, `constants/`, `utils/` (`vietnamCalendar`, `seasonalConfig`, `effectPreferenceStorage`), `context/` (tách `seasonalThemeContextState.ts` + `SeasonalThemeContext.tsx` với `themeBundleCache` render-time derivation), `registry/seasonalThemes.ts`.
3. **Phase 3 — Christmas Plugin & Lazy Bundle**: Tạo toàn bộ `themes/christmas/` (`constants`, `calendar`, `christmas.css`, `descriptor`, `bundle`, `components/*` gồm `ChristmasBrandLogo`, `LoginChristmasBadge`, `PeekingReindeerOverlay` dạng overlay thuần không nhận `children`), đăng ký `christmasThemeDescriptor` vào `registry/seasonalThemes.ts`.
4. **Phase 4 — 12 Neutral Slots & Core Decoupling**: Tạo 12 slot component trong `slots/`, viết lại `index.ts` trung lập, refactor 6 file core, xóa các file cũ ở root `seasonal-theme/`.
5. **Phase 5 — E2E & Verification**: Cập nhật `frontend/e2e/christmas-theme.spec.ts` (key mới, legacy fallback, kiểm tra không tải `/themes/christmas/` ngoài mùa), chạy `npm run lint`, `npm run build` + kiểm tra chunk `dist/assets/`, grep kiểm tra rò rỉ & `eslint-disable`, chạy Playwright E2E.

## Post-Design Constitution Check

- Tất cả các cổng kiến trúc đều **PASS** sau thiết kế.
- Ngoại lệ duy nhất được ghi nhận rõ: đọc fallback 1 chiều `dutai_christmas_snow_mode` trong `effectPreferenceStorage.ts` để di trú dữ liệu trình duyệt người dùng cuối mà không tạo alias code nội bộ.
- Không có phụ thuộc mới, không sửa backend/worker/zalo-mini-app.
