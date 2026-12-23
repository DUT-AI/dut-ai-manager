# Data Model: Trang Trí Giao Diện Giáng Sinh Phong Cách Thị Trấn Bắc Cực (Web & PWA)

**Feature**: `074-christmas-ui-theme` | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

Tính năng này thuần phía **Frontend (Web & PWA)**, không thêm/sửa bảng cơ sở dữ liệu hay endpoint Backend nào. Mô hình dữ liệu dưới đây định nghĩa các kiểu tĩnh (TypeScript Types/Interfaces), bất biến trạng thái và quy tắc lưu trữ cục bộ.

---

## 1. Enums & Literal Types

Đặt tại `frontend/src/features/seasonal-theme/types/seasonal.types.ts`:

| Tên kiểu | Giá trị hợp lệ | Ý nghĩa |
|---|---|---|
| `SeasonalConfigMode` | `'auto' \| 'christmas' \| 'off'` | Chế độ vận hành toàn hệ thống đọc từ `VITE_SEASONAL_THEME` |
| `SnowfallMode` | `'full' \| 'header' \| 'off'` | Chế độ hiệu ứng tuyết rơi do cá nhân từng thành viên chọn |
| `CountdownPhase` | `'countdown' \| 'christmas_eve' \| 'christmas_day' \| 'year_end'` | Giai đoạn đếm ngược Giáng sinh theo lịch Việt Nam (`UTC+7`) |

---

## 2. Value Objects & State Models

### `VietnamCalendarDate`
Đại diện cho ngày hiện tại được chiếu sang múi giờ `Asia/Ho_Chi_Minh` (`UTC+7`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `year` | `number` | Năm dương lịch (ví dụ `2026`) |
| `month` | `number` | Tháng từ `1` đến `12` |
| `day` | `number` | Ngày từ `1` đến `31` |

### `CountdownDisplay`
Kết quả tính toán hiển thị cho dòng đếm ngược trên `WinterCabinDioramaCard`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `phase` | `CountdownPhase` | Giai đoạn lễ hiện hành |
| `label` | `string` | Văn bản tiếng Việt hiển thị cho người dùng (không bao giờ chứa số âm) |
| `daysRemaining` | `number \| null` | Số ngày còn lại tới `25/12` khi ở giai đoạn `countdown`/`christmas_eve`/`christmas_day`; `null` khi ở `year_end` |

### `SnowmanWishItem`
Một lời chúc hoặc lời nhắc vui mang bản sắc CLB DUT AI hiển thị luân phiên trong bong bóng thoại của `WavingSnowmanWidget`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `id` | `string` | Khóa định danh duy nhất (dùng làm React key / kiểm thử) |
| `text` | `string` | Nội dung lời chúc ngắn gọn (1–2 câu tiếng Việt) |

### `SeasonalThemeState`
Trạng thái cung cấp qua `SeasonalThemeContext` (bắt buộc sử dụng qua `useSeasonalTheme()` bên trong `SeasonalThemeProvider`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `configMode` | `SeasonalConfigMode` | Giá trị sau chuẩn hóa của `VITE_SEASONAL_THEME` (mặc định `'auto'`) |
| `isChristmasActive` | `boolean` | `true` nếu chủ đề Giáng sinh đang kích hoạt trên toàn ứng dụng |
| `snowMode` | `SnowfallMode` | Chế độ tuyết rơi hiện tại |
| `prefersReducedMotion` | `boolean` | Kết quả từ `window.matchMedia('(prefers-reduced-motion: reduce)')` |
| `countdown` | `CountdownDisplay` | Thông tin đếm ngược Giáng sinh theo ngày Việt Nam |
| `cycleSnowMode` | `() => void` | Chuyển luân phiên `full → header → off → full` và lưu xuống `localStorage` |
| `setSnowMode` | `(mode: SnowfallMode) => void` | Gán trực tiếp một chế độ tuyết cụ thể và lưu xuống `localStorage` |

---

## 3. State Transitions

### A. Vòng chuyển trạng thái hiệu ứng tuyết (`cycleSnowMode`)

```text
full  ──(bấm ❄️)──►  header  ──(bấm ❄️)──►  off  ──(bấm ❄️)──►  full
```

- **Khởi tạo mặc định**:
  1. Đọc khóa `dutai_christmas_snow_mode` từ `localStorage` (bọc `try/catch`).
  2. Nếu tồn tại giá trị hợp lệ (`'full' \| 'header' \| 'off'`), dùng giá trị đó.
  3. Nếu không có (hoặc không hợp lệ/bị chặn storage): nếu `prefersReducedMotion === true` thì khởi tạo `'off'`, ngược lại khởi tạo `'full'`.

### B. Vòng đời kích hoạt chủ đề (`isChristmasActive`)

| `configMode` | Ngày theo giờ Việt Nam (`UTC+7`) | `isChristmasActive` |
|---|---|---|
| `'christmas'` | Bất kỳ | `true` |
| `'off'` | Bất kỳ | `false` |
| `'auto'` | `01/12` – `31/12` hoặc `01/01` – `02/01` | `true` |
| `'auto'` | `03/01` – `30/11` | `false` |

### C. Quy tắc đếm ngược (`CountdownDisplay`)

| Điều kiện ngày (`Asia/Ho_Chi_Minh`) | `phase` | `label` | `daysRemaining` |
|---|---|---|---|
| `month === 12 && day < 24` | `'countdown'` | ``Còn ${25 - day} ngày tới Noel`` | `25 - day` |
| `month === 12 && day === 24` | `'christmas_eve'` | `'Đêm Giáng sinh an lành'` | `1` |
| `month === 12 && day === 25` | `'christmas_day'` | `'Chúc mừng Giáng sinh!'` | `0` |
| `(month === 12 && day >= 26) \|\| (month === 1 && day <= 2)` | `'year_end'` | `'Chúc mừng năm mới!'` | `null` |
| Ngoài khoảng trên (chỉ khi ép bật `'christmas'`) | `'countdown'` | `'Mùa lễ an lành!'` | `null` |

### D. Chu kỳ lời chúc trên `WavingSnowmanWidget`

Trạng thái cục bộ `wishIndex: number | null` (khởi tạo `null` = đang ẩn):

```text
null (ẩn) ──(click)──► 0 ──(click)──► 1 ──► ... ──► N-1 ──(click)──► null (ẩn)
```

- Khi prop `chatOpen` chuyển thành `true` (người dùng mở khung trò chuyện của `FloatingChatButton`), `wishIndex` tự động đặt lại về `null` để tránh chồng lấn UI.

---

## 4. LocalStorage Persistence Schema

| Key | Giá trị hợp lệ | Thời gian lưu | Xử lý lỗi |
|---|---|---|---|
| `dutai_christmas_snow_mode` | `'full' \| 'header' \| 'off'` | Vĩnh viễn theo trình duyệt người dùng | Bọc `try/catch` khi đọc/ghi; nếu storage bị chặn hoặc dữ liệu hỏng thì không throw lỗi và dùng giá trị mặc định trong phiên |

---

## 5. Validation Rules

- **Strict Env Parsing**: `parseSeasonalConfigMode(raw?: string): SeasonalConfigMode` chỉ nhận đúng `'auto' | 'christmas' | 'off'` (không phân biệt hoa/thường sau `.trim().toLowerCase()`); mọi giá trị khác rơi về `'auto'`.
- **No Negative Countdown**: `CountdownDisplay.daysRemaining` nếu khác `null` luôn thỏa `>= 0`.
- **Read-Only Reference Constants**: Danh sách lời chúc `SNOWMAN_WISHES` là hằng số bất biến (`readonly SnowmanWishItem[]`), chứa 4–5 câu ngắn gọn, không chứa mã Markdown thô.
