# UI & Configuration Contracts: Trang Trí Giao Diện Giáng Sinh (Web & PWA)

**Feature**: `074-christmas-ui-theme` | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

Tính năng không thay đổi bất kỳ REST API Backend nào. Tài liệu này định nghĩa hợp đồng cấu hình, hợp đồng Context/Component nội bộ và quy trình cập nhật tài nguyên tĩnh PWA.

---

## 1. Environment Configuration Contract

Biến môi trường khai báo tại `.env` gốc (đọc qua Vite `envDir: '../'`):

```env
# Chế độ chủ đề mùa lễ: auto (01/12-02/01 giờ VN) | christmas (bắt buộc bật) | off (bắt buộc tắt)
VITE_SEASONAL_THEME=auto
```

- Được đọc tại duy nhất một nơi (`frontend/src/features/seasonal-theme/utils/seasonalCalendar.ts`).
- Không cần khai báo secret hay biến môi trường phía Backend.

---

## 2. Context & Hook Contract

### `SeasonalThemeProvider`
- Props: `{ children: ReactNode }`
- Trách nhiệm:
  1. Đọc `VITE_SEASONAL_THEME`, tính `isChristmasActive` và `countdown` theo `Asia/Ho_Chi_Minh`.
  2. Lắng nghe thay đổi `prefers-reduced-motion` qua `MediaQueryList`.
  3. Quản lý `snowMode` đồng bộ với `snowPreferenceStorage`.
  4. Tự động cập nhật thẻ `<link rel="icon">` trong `<head>` sang `/logo-christmas.svg` (với `type="image/svg+xml"`) khi `isChristmasActive === true`, và hoàn nguyên về `/logo.jpg` khi `false`.

### `useSeasonalTheme()`
- Trả về: `SeasonalThemeState` (xem [data-model.md](../data-model.md)).
- **Fail-Fast (Nguyên tắc XIV)**: Ném `Error('useSeasonalTheme must be used within SeasonalThemeProvider')` nếu được gọi bên ngoài Provider.

---

## 3. Mount Point Integration Contracts

Toàn bộ phần tích hợp vào mã nguồn sẵn có được giữ mỏng tối đa (chỉ import từ barrel `@/features/seasonal-theme`):

| File hiện có | Vai trò tích hợp | Hành vi khi `isChristmasActive === false` |
|---|---|---|
| `frontend/src/App.tsx` | Bọc `SeasonalThemeProvider` quanh `AppContent`. Khi `isChristmasActive && snowMode === 'full' && !isRobotRoute`, render `<SnowfallCanvas variant="full" />` phủ `fixed inset-0 pointer-events-none z-40`. | Không render `SnowfallCanvas`; giữ nguyên DOM gốc. |
| `frontend/src/components/MainLayout/Header.tsx` | Khi active: thay `<img>` logo bằng `<ChristmasRobotLogo />`, gắn `<ChristmasHeaderDecor />` (dây đèn fairy-light + xe trượt tuyết + `<SnowfallCanvas variant="header" />` khi `snowMode === 'header'`), và thêm `<SnowModeToggleButton />` vào cụm nút bên phải. | Render `<img src={Logo} />` gốc, không đèn, không xe trượt tuyết, không nút `❄️`. |
| `frontend/src/pages/DashboardPage.tsx` | Trong `SidebarContent` (dùng chung cho cả `Sider` máy tính và `Drawer` di động): khi active hiển thị `<WinterCabinDioramaCard />` thay cho hộp `ONLINE` mặc định. Giữ nguyên nhánh `isRobotPage` hoàn toàn sạch sẽ. | Render đúng hộp `ONLINE` mặc định hiện có. |
| `frontend/src/pages/HomePage.tsx` | Khi active: hiển thị `<FestiveGreetingBadge />` cạnh lời chào `<h1>`, và bọc `<MonthSummaryCard />` bằng `<PeekingReindeerOverlay>` (không sửa logic/props bên trong `MonthSummaryCard.tsx`). | Hiển thị tiêu đề `<h1>` và `<MonthSummaryCard />` nguyên bản. |
| `frontend/src/features/chatbot/components/FloatingChatButton.tsx` | Khi active: gắn `<SantaHatAccent />` ở góc trên nút FAB, và hiển thị `<WavingSnowmanWidget chatOpen={isOpen} />` ngay bên trái nút FAB. | Render nút `FloatingChatButton` nguyên bản. |
| `frontend/src/features/auth/pages/LoginPage.tsx` | Khi active: thay logo tròn bằng `<ChristmasRobotLogo />`, bọc card đăng nhập với `<LoginWreathOverlay />`, thêm huy hiệu chúc gọn bên trong card, và render `<LoginWinterCornerScene />` (`hidden md:block`) ở góc dưới bên phải trang. | Render `LoginPage` nguyên bản với `logo.jpg` và `background.png`. |

---

## 4. Component Public Props Contracts

| Component | Props | Mô tả ngắn |
|---|---|---|
| `SnowfallCanvas` | `{ variant: 'full' \| 'header' }` | `<canvas>` 2D vẽ tuyết rơi + hộp quà nhỏ (`full`) hoặc tuyết trắng trên nền tối (`header`). |
| `ChristmasRobotLogo` | `{ className?: string }` | Inline SVG chú robot DUT AI đội mũ Santa & quàng khăn đỏ, giữ dáng gốc `#0a2e6c`. |
| `ChristmasHeaderDecor` | *(không có props)* | Dây đèn fairy-light mép dưới Header + xe trượt tuyết tuần lộc (`hidden sm:block`) + `SnowfallCanvas variant="header"` khi `snowMode === 'header'`. |
| `SnowModeToggleButton` | *(không có props)* | Nút icon bông tuyết trên Header, đọc `snowMode` & gọi `cycleSnowMode()`. |
| `WinterCabinDioramaCard` | *(không có props)* | Tiểu cảnh nhà gỗ đêm đông + chỉ báo `ONLINE` + dòng đếm ngược lấy từ `useSeasonalTheme().countdown`. |
| `FestiveGreetingBadge` | *(không có props)* | Pill mùa lễ gọn cạnh lời chào trên `HomePage`. |
| `PeekingReindeerOverlay` | `{ children: ReactNode }` | Container `relative` đặt Rudolph ló đầu ở góc trên phải của `children` (`pointer-events-auto` cho hiệu ứng hover mũi đỏ). |
| `SantaHatAccent` | *(không có props)* | Mũ ông già Noel SVG nhỏ đội nghiêng góc trên nút `FloatingChatButton`. |
| `WavingSnowmanWidget` | `{ chatOpen: boolean }` | Chú người tuyết vẫy tay có thể bấm để luân phiên bong bóng lời chúc; tự ẩn bong bóng khi `chatOpen === true`. |
| `LoginWreathOverlay` | *(không có props)* | Vòng nguyệt quế lá thông & nơ đỏ đặt góc trên trái thẻ đăng nhập. |
| `LoginWinterCornerScene` | *(không có props)* | Dải đồi tuyết, cây thông, hộp quà và người tuyết ở góc dưới bên phải màn hình đăng nhập (`hidden md:block`). |

---

## 5. PWA Static Assets Contract

| Đường dẫn | Mục đích | Hoàn nguyên sau mùa lễ |
|---|---|---|
| `frontend/public/logo-christmas.svg` | Favicon runtime khi chủ đề Giáng sinh bật | Giữ hoặc xóa sau mùa lễ; khi tắt theme, `index.html` và runtime dùng `/logo.jpg` |
| `frontend/public/icons/default/icon-192x192.png` | Bản sao lưu gốc icon PWA 192×192 | Copy đè ngược lại `frontend/public/icons/icon-192x192.png` |
| `frontend/public/icons/default/icon-512x512.png` | Bản sao lưu gốc icon PWA 512×512 | Copy đè ngược lại `frontend/public/icons/icon-512x512.png` |
| `frontend/public/icons/icon-192x192.png` | Icon PWA phiên bản Robot Noel (192×192, maskable safe zone) | Phục hồi từ `icons/default/` |
| `frontend/public/icons/icon-512x512.png` | Icon PWA phiên bản Robot Noel (512×512, maskable safe zone) | Phục hồi từ `icons/default/` |
| `frontend/index.html` | Đặt `<link rel="icon" type="image/svg+xml" href="/logo-christmas.svg" />` trong đợt phát hành Noel (và `<link rel="apple-touch-icon" href="/icons/icon-192x192.png" />` đã trỏ sẵn) | Trả `href` về `/logo.jpg` sau lễ |

---

## 6. Accessibility & Performance Contract

- **Pointer Pass-Through**: Mọi lớp `<canvas>`, dây đèn, xe trượt tuyết, vòng nguyệt quế, đồi tuyết và mũ Noel đều đặt `pointer-events-none`.
- **Keyboard & Screen Reader**:
  - `SnowModeToggleButton` có `aria-label` động mô tả rõ chế độ hiện tại (ví dụ `"Chế độ tuyết: Toàn trang nhẹ. Bấm để chuyển sang Chỉ trong thanh tiêu đề"`) và `aria-pressed={snowMode !== 'off'}`.
  - `WavingSnowmanWidget` dùng thẻ `<button type="button">` có `aria-label="Mở lời chúc Giáng sinh từ người tuyết"`, bong bóng thoại có `role="status"` và `aria-live="polite"`.
  - Mọi SVG trang trí thuần túy đều có `aria-hidden="true"`.
- **Motion Safety**: Tôn trọng `prefers-reduced-motion: reduce` cả ở tầng khởi tạo JS (`snowMode = 'off'`) lẫn CSS (`animation: none`).
- **Tab Visibility**: `SnowfallCanvas` ngưng `requestAnimationFrame` khi `document.hidden === true` và tiếp tục lại ngay khi tab hiển thị.
