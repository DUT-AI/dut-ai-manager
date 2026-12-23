# Research: Trang Trí Giao Diện Giáng Sinh Phong Cách Thị Trấn Bắc Cực (Web & PWA)

**Feature**: `074-christmas-ui-theme` | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

Tài liệu này ghi nhận các quyết định kỹ thuật nền tảng cho Phase 0 trước khi thiết kế chi tiết kiến trúc và hợp đồng giao diện.

---

## R-01: Đồ họa minh họa & Biểu tượng Noel (Inline SVG + PWA PNG tĩnh + Dynamic Favicon)

- **Decision**:
  - Toàn bộ minh họa trên giao diện web (logo robot Noel cho `Header` & `LoginPage`, favicon động `/logo-christmas.svg`, tiểu cảnh nhà gỗ đêm đông, chú tuần lộc Rudolph ló đầu, người tuyết vẫy tay, xe trượt tuyết cùng hai tuần lộc, dây đèn fairy-light, vòng nguyệt quế lá thông, dải đồi tuyết góc dưới bên phải trang đăng nhập) được xây dựng dưới dạng **Inline SVG React components** đặt trong `frontend/src/features/seasonal-theme/components/`.
  - Các biểu tượng tĩnh khi cài đặt PWA lên màn hình chính thiết bị (`frontend/public/icons/icon-192x192.png` và `frontend/public/icons/icon-512x512.png`) được cập nhật bằng ảnh PNG xuất từ cùng thiết kế linh vật robot Noel. Bản gốc mặc định được lưu dự phòng tại `frontend/public/icons/default/` để hoàn nguyên tức thì sau mùa lễ.
  - Khi chủ đề Giáng sinh đang bật, `SeasonalThemeProvider` tự động đổi thuộc tính `href` (và `type`) của thẻ `<link rel="icon">` sang `/logo-christmas.svg`; khi chủ đề tắt, hoàn nguyên về `/logo.jpg`.
- **Rationale**:
  - Tổng dung lượng toàn bộ Inline SVG nhỏ gọn (~15 KB), sắc nét tuyệt đối trên mọi màn hình DPR cao, không phát sinh thêm HTTP request, và dễ gắn hiệu ứng CSS trực tiếp (mũi đỏ Rudolph sáng khi hover, khói ống khói bay, tay người tuyết vẫy, đèn thở dịu).
  - Các hệ điều hành di động/máy tính chỉ đọc icon PWA từ `manifest.json` tại thời điểm cài đặt hoặc cập nhật manifest, nên việc cung cấp file PNG tĩnh chuẩn 192×192 và 512×512 là bắt buộc để đáp ứng `FR-001`.
  - Đồng bộ động favicon giúp người dùng dễ dàng nhận ra cả khi bật/tắt bằng biến môi trường `VITE_SEASONAL_THEME`.
- **Alternatives considered**:
  - *Dùng ảnh raster PNG/WebP cho mọi nhân vật*: Nặng hơn, dễ mờ trên màn hình Retina và không thể điều khiển animation chi tiết bên trong (như mũi sáng, khói bay).
  - *Cài thêm thư viện animation/lottie bên ngoài*: Tăng bundle size không cần thiết cho một tính năng trang trí theo mùa có thể tắt sau lễ.

---

## R-02: Động cơ hiệu ứng tuyết & hộp quà rơi (HTML5 Canvas 2D)

- **Decision**:
  - Xây dựng component `SnowfallCanvas` dùng **HTML5 `<canvas>` 2D thuần** với 2 chế độ:
    - `variant="full"`: Phủ `fixed inset-0 pointer-events-none z-40` (dưới modal/dropdown quan trọng nếu cần hoặc vẫn luôn `pointer-events-none`), ~22 hạt rơi chậm (~15% là hộp quà nhỏ màu đỏ trầm/xanh thông kèm ruy-băng vàng kem, ~85% là bông tuyết ánh xanh băng `#60a5fa` / `#93c5fd` có lõi trắng để nổi bật trên cả nền tối lẫn nền sáng).
    - `variant="header"`: Phủ `absolute inset-0 pointer-events-none` bên trong `Header` nền tối (`overflow-hidden`), ~28 hạt tuyết trắng xanh `#e0f2fe` rơi gọn trong khung thanh tiêu đề.
  - Tự động giới hạn `devicePixelRatio` tối đa ở `2`, tạm dừng vòng lặp `requestAnimationFrame` khi tab bị ẩn thông qua sự kiện `visibilitychange` (`document.hidden === true`), và dọn dẹp (`cancelAnimationFrame`, `removeEventListener`) sạch sẽ khi unmount.
  - Thích ứng màu tuyết theo vị trí `y` ở chế độ `full`: vùng `y < 64` (đè lên `Header` tối) dùng màu sáng `#e0f2fe`, vùng `y >= 64` (nền sáng `#f8fafc` hoặc nền trắng trang đăng nhập) dùng tông xanh băng pastel có bóng mềm để không bị chìm.
- **Rationale**:
  - Vẽ trên `<canvas>` giữ ổn định 60fps với mức tiêu thụ CPU/pin rất thấp, chỉ thêm 1 node DOM duy nhất thay vì hàng chục node DOM animate liên tục.
  - `pointer-events: none` đảm bảo tuyệt đối `SC-001` (không bao giờ chặn click, chạm, cuộn hay nhập liệu).
- **Alternatives considered**:
  - *Tạo hàng chục thẻ `<div>` CSS animation*: Dễ gây reflow/paint tốn pin trên thiết bị di động và khó thích ứng màu hạt theo nền sáng/tối.
  - *Dùng thư viện `tsparticles` hoặc `canvas-confetti`*: Dư thừa so với nhu cầu vẽ tuyết + hộp quà nhỏ tinh tế và làm nặng bundle.

---

## R-03: Tính toán khung ngày mùa lễ & đếm ngược theo giờ Việt Nam (`UTC+7`)

- **Decision**:
  - Tách các hàm thuần túy (pure functions) vào `frontend/src/features/seasonal-theme/utils/seasonalCalendar.ts` sử dụng API chuẩn của trình duyệt `Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' })` (không cài thêm thư viện ngày giờ).
  - Quy tắc khung thời gian hoạt động mặc định (`configMode === 'auto'`):
    - `isInChristmasWindow(date)`: trả về `true` khi `month === 12` (từ `01/12` đến `31/12`) hoặc `(month === 1 && day <= 2)` (`01/01` đến hết `02/01`).
  - Quy tắc nhãn đếm ngược (`getChristmasCountdown(date)`):
    - `month === 12 && day < 24`: `phase: 'countdown'`, `label: "Còn ${25 - day} ngày tới Noel"`, `daysRemaining: 25 - day`.
    - `month === 12 && day === 24`: `phase: 'christmas_eve'`, `label: "Đêm Giáng sinh an lành"`, `daysRemaining: 1`.
    - `month === 12 && day === 25`: `phase: 'christmas_day'`, `label: "Chúc mừng Giáng sinh!"`, `daysRemaining: 0`.
    - `(month === 12 && day >= 26) || (month === 1 && day <= 2)`: `phase: 'year_end'`, `label: "Chúc mừng năm mới!"`, `daysRemaining: null`.
    - Ngoài khoảng trên (chỉ xảy ra khi vận hành ép bật `VITE_SEASONAL_THEME=christmas` để xem trước): trả về `phase: 'countdown'` nếu trước `24/12` hoặc `"Mùa lễ an lành!"` — tuyệt đối không trả về số âm.
- **Rationale**:
  - Tuân thủ tinh thần Nguyên tắc III (chuẩn hóa hiển thị theo `Asia/Ho_Chi_Minh`), không phụ thuộc múi giờ máy tính của người dùng hay cấu hình `dayjs` plugins.
  - Hàm thuần túy dễ kiểm thử đơn vị và dễ mock thời gian trong Playwright E2E (`page.clock`).
- **Alternatives considered**:
  - *Dùng `new Date().getMonth()` cục bộ*: Sai lệch khi người dùng đặt múi giờ thiết bị khác `UTC+7`.
  - *Thêm plugin `dayjs/plugin/timezone`*: Không cần thiết vì `Intl.DateTimeFormat` đã có sẵn trên mọi trình duyệt hiện đại.

---

## R-04: Cơ chế cấu hình ghi đè toàn hệ thống

- **Decision**:
  - Sử dụng biến môi trường Vite `VITE_SEASONAL_THEME` (được load từ file `.env` ở thư mục gốc do `frontend/vite.config.ts` cấu hình `envDir: '../'`), chấp nhận 3 giá trị:
    - `'auto'` (mặc định khi bỏ trống hoặc giá trị không hợp lệ): kích hoạt theo khung ngày `01/12`–`02/01` giờ Việt Nam.
    - `'christmas'`: bắt buộc bật chủ đề bất kể ngày hiện tại (phục vụ kiểm duyệt/demo sớm).
    - `'off'`: bắt buộc tắt chủ đề ngay lập tức để hoàn nguyên giao diện nguyên bản.
  - Ghi chú đầy đủ biến `VITE_SEASONAL_THEME=auto` và 3 giá trị hợp lệ trong `.env.template` ở thư mục gốc.
- **Rationale**:
  - Không đòi hỏi thay đổi Database hay API Backend, đúng với yêu cầu `Assumptions` trong `spec.md` và đáp ứng `SC-005` (1 thao tác cấu hình duy nhất).
  - Rủi ro bằng 0 đối với hệ thống backend và phân quyền hiện tại.
- **Alternatives considered**:
  - *Tạo bảng `system_settings` ở Backend + trang Admin*: Quá phức tạp cho trang trí theo mùa ngắn hạn và vi phạm phạm vi gọn nhẹ của tính năng.

---

## R-05: Tôn trọng `prefers-reduced-motion` & An toàn lưu trữ cục bộ

- **Decision**:
  - Tách logic đọc/ghi `localStorage` vào `frontend/src/features/seasonal-theme/utils/snowPreferenceStorage.ts` với khóa `dutai_christmas_snow_mode`, bọc `try/catch` đầy đủ để không phát sinh lỗi ở chế độ ẩn danh hoặc trình duyệt chặn storage.
  - Validate nghiêm ngặt giá trị đọc ra: chỉ chấp nhận `'full' | 'header' | 'off'`; các giá trị khác hoặc khi chưa lưu sẽ rơi về mặc định:
    - Nếu `window.matchMedia('(prefers-reduced-motion: reduce)').matches` là `true` → mặc định `'off'`.
    - Ngược lại → mặc định `'full'`.
  - Mọi CSS `@keyframes` trang trí (đèn fairy-light thở dịu, xe trượt tuyết lướt ngang, khói ống khói, sao lấp lánh, tay người tuyết vẫy, mũi Rudolph sáng) đều khai báo block `@media (prefers-reduced-motion: reduce)` để chuyển sang trạng thái tĩnh.
- **Rationale**:
  - Đảm bảo `FR-005`, `SC-006` và các tình huống biên về trình duyệt hạn chế lưu trữ cục bộ.
- **Alternatives considered**:
  - *Ghi `localStorage` trực tiếp trong component UI*: Vi phạm tính module hóa và dễ lỗi crash khi storage bị chặn.

---

## R-06: Chính sách miễn trừ màn hình chuyên dụng & Thiết kế Responsive

- **Decision**:
  - **Miễn trừ Robot Check-in**: Mọi đường dẫn khớp `pathname.startsWith('/dashboard/robot')` (khớp với `isRobotPage` sẵn có trong `DashboardPage.tsx`) được loại trừ khỏi `SnowfallCanvas variant="full"` và không hiển thị bất kỳ lớp trang trí Giáng sinh nào.
  - **Màn hình nhỏ (`< 768px` / `375px`)**:
    - Ẩn dải đồi tuyết góc dưới bên phải trang đăng nhập (`hidden md:block`).
    - Ẩn xe trượt tuyết lướt ngang thanh tiêu đề trên màn hình quá hẹp (`hidden sm:block`) để giữ tiêu đề và các nút trên `Header` thoáng sạch.
    - Giữ nút bông tuyết `❄️` truy cập được trên mọi kích thước màn hình (`Header` thu nhỏ gọn hợp lý).
    - Thẻ tiểu cảnh nhà gỗ `WinterCabinDioramaCard` hiển thị đầy đủ trong cả `Sider` máy tính và `Drawer` menu di động.
    - Chú người tuyết `WavingSnowmanWidget` tự thu gọn hợp lý ở góc dưới phải và tự đóng bong bóng thoại ngay khi người dùng mở khung chat của `FloatingChatButton`.
- **Rationale**:
  - Đáp ứng trực tiếp `FR-012` và `SC-003` (0 tràn ngang, 0 che khuất nội dung ở các kích thước `375px`, `768px`, `1280px+`).
- **Alternatives considered**:
  - *Ẩn toàn bộ trang trí trên mobile*: Mất đi không khí Giáng sinh trên thiết bị thành viên hay dùng nhất.
