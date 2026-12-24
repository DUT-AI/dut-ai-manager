# Data Model: Tái cấu trúc `seasonal-theme` theo OCP

Feature này hoàn toàn phía frontend (không có bảng database hay backend DTO). Dưới đây là các thực thể TypeScript canonical và ràng buộc kiểu dữ liệu tại `frontend/src/features/seasonal-theme/types/seasonal.types.ts`.

## 1. `VietnamCalendarDate`

Biểu diễn ngày lịch quy chiếu theo múi giờ `Asia/Ho_Chi_Minh`.

| Field | Type | Constraint | Mô tả |
|---|---|---|---|
| `VietnamCalendarDate.year` | `number` | required, 4-digit integer | Năm theo giờ Việt Nam (VD: `2026`). |
| `VietnamCalendarDate.month` | `number` | required, integer `1..12` | Tháng theo giờ Việt Nam. |
| `VietnamCalendarDate.day` | `number` | required, integer `1..31` | Ngày trong tháng theo giờ Việt Nam. |

## 2. `AmbientEffectMode`

Union type cho cường độ hiệu ứng nền (tuyết rơi, hoa rơi...).

- Allowed values: `'full' | 'header' | 'off'`
- Default: `prefersReducedMotion ? 'off' : 'full'`
- Persistence: ghi vào `localStorage` key `dutai_seasonal_effect_mode`; đọc fallback từ `dutai_christmas_snow_mode`.

## 3. `SeasonalConfigValue`

Giá trị đã chuẩn hóa từ `import.meta.env.VITE_SEASONAL_THEME`.

- Type: `'auto' | 'off' | (string & {})`
- Validation rule:
  - Trim & lowercase chuỗi đầu vào.
  - `'off'` → `'off'`.
  - Trùng `descriptor.id` của bất kỳ theme nào trong `SEASONAL_THEMES` → trả về `descriptor.id`.
  - Thiếu, rỗng hoặc không hợp lệ → fallback `'auto'`.

## 4. `SeasonalFaviconConfig`

| Field | Type | Constraint | Mô tả |
|---|---|---|---|
| `SeasonalFaviconConfig.href` | `string` | required, non-empty absolute public path | Đường dẫn favicon khi theme active (VD: `'/logo-christmas.svg'`). |
| `SeasonalFaviconConfig.type` | `string` | required, valid MIME type | MIME type của favicon (VD: `'image/svg+xml'`, `'image/jpeg'`). |

## 5. `SeasonalThemeDescriptor`

Metadata nhẹ nạp sẵn (eager) trong `registry/seasonalThemes.ts`.

| Field | Type | Constraint | Mô tả |
|---|---|---|---|
| `SeasonalThemeDescriptor.id` | `string` | required, unique lowercase slug | Mã định danh duy nhất (VD: `'christmas'`). |
| `SeasonalThemeDescriptor.name` | `string` | required, non-empty | Tên hiển thị tiếng Việt (VD: `'Giáng sinh'`). |
| `SeasonalThemeDescriptor.priority` | `number` | required, integer | Độ ưu tiên; số lớn hơn thắng khi nhiều theme cùng khớp ngày trong chế độ `'auto'`. |
| `SeasonalThemeDescriptor.favicon` | `SeasonalFaviconConfig` | required | Cấu hình favicon động khi theme active. |
| `SeasonalThemeDescriptor.supportsAmbientEffect` | `boolean` | required | Cho phép hiển thị `<SeasonalBackdrop />` và `<SeasonalEffectToggle />`. |
| `SeasonalThemeDescriptor.isActive` | `(date: VietnamCalendarDate) => boolean` | required, pure function | Kiểm tra chủ đề có hiệu lực vào ngày lịch Việt Nam truyền vào. |
| `SeasonalThemeDescriptor.loadBundle` | `() => Promise<SeasonalThemeBundle>` | required, dynamic import | Hàm nạp gói tài nguyên lazy của chủ đề (không static import ở `descriptor.ts`). |

## 6. `SeasonalThemeSlots`

Tập hợp component giao diện tùy chọn mà một theme bundle cung cấp.

| Field | Type | Constraint |
|---|---|---|
| `SeasonalThemeSlots.Backdrop` | `ComponentType<{ variant: 'full' \| 'header' }>` | optional |
| `SeasonalThemeSlots.HeaderDecor` | `ComponentType` | optional |
| `SeasonalThemeSlots.BrandLogo` | `ComponentType<{ variant: 'header' \| 'login' }>` | optional |
| `SeasonalThemeSlots.EffectToggle` | `ComponentType` | optional |
| `SeasonalThemeSlots.SidebarCard` | `ComponentType` | optional |
| `SeasonalThemeSlots.GreetingBadge` | `ComponentType` | optional |
| `SeasonalThemeSlots.CardDecoratorOverlay` | `ComponentType` | optional (sibling overlay, không bọc `children`) |
| `SeasonalThemeSlots.cardDecoratorWrapperClassName` | `string` | optional (class wrapper khi `CardDecoratorOverlay` được render) |
| `SeasonalThemeSlots.LoginScene` | `ComponentType` | optional |
| `SeasonalThemeSlots.LoginCardOverlay` | `ComponentType` | optional |
| `SeasonalThemeSlots.LoginBadge` | `ComponentType` | optional |
| `SeasonalThemeSlots.FabCompanion` | `ComponentType<{ chatOpen: boolean }>` | optional |
| `SeasonalThemeSlots.FabAccent` | `ComponentType` | optional |

## 7. `SeasonalThemeBundle`

| Field | Type | Constraint | Mô tả |
|---|---|---|---|
| `SeasonalThemeBundle.slots` | `SeasonalThemeSlots` | required | Map các slot component đã nạp cùng CSS side-effect. |

## 8. `SeasonalThemeState`

Trạng thái public cung cấp qua `SeasonalThemeContext`.

| Field | Type | Constraint | Mô tả |
|---|---|---|---|
| `SeasonalThemeState.configValue` | `SeasonalConfigValue` | required | Giá trị cấu hình đã chuẩn hóa. |
| `SeasonalThemeState.activeTheme` | `SeasonalThemeDescriptor \| null` | required | Descriptor đang kích hoạt (hoặc `null` nếu ngoài mùa / `'off'`). |
| `SeasonalThemeState.activeSlots` | `SeasonalThemeSlots \| null` | required | Slots của đúng `activeTheme.id` (hoặc `null` nếu chưa tải xong / lỗi). |
| `SeasonalThemeState.isThemeBundleLoaded` | `boolean` | required | `true` chỉ khi `activeTheme !== null && activeSlots !== null`. |
| `SeasonalThemeState.calendarDate` | `VietnamCalendarDate` | required | Ngày lịch Việt Nam hiện tại (làm mới mỗi 60s & khi `visibilitychange`). |
| `SeasonalThemeState.effectMode` | `AmbientEffectMode` | required | Chế độ hiệu ứng nền hiện tại. |
| `SeasonalThemeState.prefersReducedMotion` | `boolean` | required | Phản ánh `prefers-reduced-motion: reduce`. |
| `SeasonalThemeState.cycleEffectMode` | `() => void` | required | Xoay vòng `full -> header -> off -> full` và ghi `localStorage`. |
| `SeasonalThemeState.setEffectMode` | `(mode: AmbientEffectMode) => void` | required | Gán trực tiếp chế độ hiệu ứng và ghi `localStorage`. |

## 9. Thực thể nội bộ riêng của gói `themes/christmas/`

Không xuất ra ngoài `features/seasonal-theme/index.ts`:
- `CountdownPhase = 'countdown' | 'christmas_eve' | 'christmas_day' | 'year_end'`
- `CountdownDisplay = { phase: CountdownPhase; label: string; daysRemaining: number | null }`
- `SnowmanWishItem = { id: string; text: string }`
