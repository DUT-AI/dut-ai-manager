# UI & Module Contracts: `seasonal-theme` (OCP Slot + Registry)

## 1. Public Barrel Contract (`frontend/src/features/seasonal-theme/index.ts`)

Chỉ được export các symbol trung lập sau (tuyệt đối **không** export bất kỳ symbol `Christmas*`, `Snow*`, `Winter*`, `Festive*`, `Peeking*`, `SantaHat*`, `Waving*`, `LoginWreath*`, `LoginWinter*`, `Countdown*`):

- Provider & hook: `SeasonalThemeProvider`, `useSeasonalTheme`
- 12 Slot components: `SeasonalBackdrop`, `SeasonalHeaderDecor`, `SeasonalBrandLogo`, `SeasonalEffectToggle`, `SeasonalSidebarCard`, `SeasonalGreetingBadge`, `SeasonalCardDecorator`, `SeasonalLoginScene`, `SeasonalLoginCardOverlay`, `SeasonalLoginBadge`, `SeasonalFabCompanion`, `SeasonalFabAccent`
- Registry & helpers chung: `SEASONAL_THEMES`, `resolveActiveTheme`, `getVietnamCalendarDate`, `parseSeasonalConfigValue`, `readEnvSeasonalConfigValue`, `readStoredEffectMode`, `writeStoredEffectMode`
- Constants & types trung lập: `EFFECT_MODE_STORAGE_KEY`, `LEGACY_SNOW_MODE_STORAGE_KEY`, `DEFAULT_FAVICON_HREF`, `DEFAULT_FAVICON_TYPE`, `VALID_EFFECT_MODES`, `EFFECT_MODE_CYCLE`, `CALENDAR_REFRESH_INTERVAL_MS`, và toàn bộ type từ `types/seasonal.types.ts`.

## 2. Contract 12 Slot Components (`slots/*.tsx`)

| Slot component | Props | Render khi không active / chưa tải | Render khi bundle active | Call site |
|---|---|---|---|---|
| `SeasonalBackdrop` | `{ disabled?: boolean }` | `null` | `activeSlots.Backdrop` với `variant="full"` khi `activeTheme?.supportsAmbientEffect && effectMode === 'full' && !disabled` | `frontend/src/App.tsx` (`disabled={isRobotRoute}`) |
| `SeasonalHeaderDecor` | *(none)* | `null` | `activeSlots.HeaderDecor` | `frontend/src/components/MainLayout/Header.tsx` |
| `SeasonalBrandLogo` | `{ variant: 'header' \| 'login'; fallback: ReactNode }` | `fallback` | `activeSlots.BrandLogo` với `variant` | `Header.tsx` (`'header'`), `LoginPage.tsx` (`'login'`) |
| `SeasonalEffectToggle` | *(none)* | `null` | `activeSlots.EffectToggle` khi `activeTheme?.supportsAmbientEffect` | `Header.tsx` |
| `SeasonalSidebarCard` | `{ fallback: ReactNode }` | `fallback` | `activeSlots.SidebarCard` | `frontend/src/pages/DashboardPage.tsx` |
| `SeasonalGreetingBadge` | *(none)* | `null` | `activeSlots.GreetingBadge` | `frontend/src/pages/HomePage.tsx` |
| `SeasonalCardDecorator` | `{ children: ReactNode }` | `<div className="relative"><div className="relative z-10">{children}</div></div>` | `<div className={cardDecoratorWrapperClassName ?? 'relative'}><Overlay /><div className="relative z-10">{children}</div></div>` (sibling overlay, **không** bọc `children`) | `HomePage.tsx` |
| `SeasonalLoginScene` | *(none)* | `null` | `activeSlots.LoginScene` | `frontend/src/features/auth/pages/LoginPage.tsx` |
| `SeasonalLoginCardOverlay` | *(none)* | `null` | `activeSlots.LoginCardOverlay` | `LoginPage.tsx` |
| `SeasonalLoginBadge` | *(none)* | `null` | `activeSlots.LoginBadge` | `LoginPage.tsx` |
| `SeasonalFabCompanion` | `{ chatOpen: boolean }` | `null` | `activeSlots.FabCompanion` với `chatOpen` | `frontend/src/features/chatbot/components/FloatingChatButton.tsx` |
| `SeasonalFabAccent` | `{ hidden?: boolean }` | `null` | `null` nếu `hidden === true`, ngược lại `activeSlots.FabAccent` | `FloatingChatButton.tsx` (`hidden={isOpen}`) |

## 3. Environment & Storage Contract

- **Env var**: `VITE_SEASONAL_THEME`
  - `auto` (mặc định nếu thiếu hoặc không hợp lệ): kích hoạt theo `isActive(vnDate)` và `priority` cao nhất.
  - `off`: tắt toàn bộ theme mùa lễ, không tải bundle nào.
  - `<theme_id>` (VD: `christmas`): ép bật đúng theme có `id` tương ứng bất kể ngày tháng.
- **`localStorage`**:
  - Key ghi chính: `dutai_seasonal_effect_mode` (`'full' | 'header' | 'off'`).
  - Key đọc fallback 1 chiều: `dutai_christmas_snow_mode`.
  - Mọi lỗi truy cập `localStorage` được nuốt an toàn và fallback về `prefersReducedMotion ? 'off' : 'full'`.

## 4. Favicon & PWA Icon Contract

- `frontend/index.html` mặc định `<link rel="icon" type="image/jpeg" href="/logo.jpg" />`.
- `frontend/public/icons/icon-192x192.png` và `icon-512x512.png` là icon gốc DUT AI quanh năm.
- `SeasonalThemeProvider` chỉ cập nhật `<link rel="icon">` runtime sang `activeTheme.favicon` khi `activeTheme !== null`, và khôi phục về `{ href: '/logo.jpg', type: 'image/jpeg' }` khi `activeTheme === null`.
