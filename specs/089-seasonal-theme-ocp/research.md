# Research & Design Decisions: Tái cấu trúc `seasonal-theme` theo OCP

## D1. Kiến trúc plugin: Metadata Registry + 1 Lazy Bundle/mùa + Slot định danh

- **Decision**: Dùng Phương án 1 — vỏ eager chỉ chứa `SeasonalThemeDescriptor` nhẹ (metadata + hàm `isActive` + `loadBundle()`), mỗi mùa gom toàn bộ component và CSS vào 1 `bundle.ts` tải động, và 6 file core gọi 12 slot component trung lập định danh (`<SeasonalBackdrop />`, `<SeasonalBrandLogo />`, ...).
- **Rationale**:
  - Đạt 0 byte JS/SVG/Canvas/CSS của mùa lễ ngoài mùa hoặc khi `VITE_SEASONAL_THEME=off`.
  - Khi vào mùa, chỉ cần 1 lượt tải chunk đồng bộ → không gặp pop-in rời rạc.
  - JSX tại 6 file core dễ đọc và tự đóng hoàn toàn trước mọi mùa lễ mới.
- **Alternatives considered**:
  - `React.lazy` tách lẻ từng slot + `<Suspense>` (sinh ~10 chunk tải lệch nhịp, dễ remount `monthSummaryCard`).
  - 1 component đa năng `<SeasonalSlot name="..." />` (kiểu discriminated union phức tạp hơn, kém tường minh khi đọc JSX ở core).

## D2. Tách CSS theo mùa bằng side-effect import trong `bundle.ts`

- **Decision**: Xóa `@import "./features/seasonal-theme/seasonal-theme.css";` khỏi `frontend/src/index.css`; chuyển CSS sang `themes/christmas/christmas.css` và chỉ import side-effect tại dòng đầu của `themes/christmas/bundle.ts`.
- **Rationale**: Vite/Rollup tự động tách CSS chỉ được import từ dynamic entry thành 1 file CSS chunk đi cùng chunk JS đó. Nhờ vậy, ngoài mùa không tải keyframe hay selector của Noel.
- **Alternatives considered**: Giữ CSS trong `index.css` (vi phạm mục tiêu 0 byte ngoài mùa và dễ phình khi thêm nhiều mùa).

## D3. Suy ra cache hit của `themeBundleCache` ngay khi render

- **Decision**: Lưu `themeBundleCache = new Map<string, SeasonalThemeBundle>()` ở module scope. Trong `SeasonalThemeProvider`, tra cứu `themeBundleCache.get(activeTheme.id)` đồng bộ trong render (không gọi `setState` đồng bộ trong `useEffect`), và chỉ gọi `setState` bên trong callback `.then()` bất đồng bộ của `activeTheme.loadBundle()` với cờ `let cancelled = false`.
- **Rationale**: `frontend/eslint.config.js` bật `reactHooks.configs.flat.recommended` (bao gồm rule `react-hooks/set-state-in-effect`). Thiết kế này vừa không vi phạm lint, vừa tránh flash UI khi quay lại theme đã cache, vừa chống race condition khi đổi theme/unmount.
- **Alternatives considered**: Dùng `setState` đồng bộ trong `useEffect` (fail ESLint); dùng `eslint-disable` (trái yêu cầu không tắt rule).

## D4. Thiết kế `SeasonalCardDecorator` dạng sibling overlay

- **Decision**: `PeekingReindeerOverlay` được đổi thành component chỉ render phần hình ảnh overlay (không nhận `children`). `SeasonalCardDecorator` luôn giữ cây DOM `<div className={wrapperClassName}>{Overlay && <Overlay />}<div className="relative z-10">{children}</div></div>`.
- **Rationale**: Nếu dùng pattern `<Overlay>{children}</Overlay>` khi `Overlay` chưa tải xong thì `children` (`monthSummaryCard`) nằm ở độ sâu khác, dẫn đến unmount/remount toàn bộ thẻ dữ liệu ngay khi chunk tải xong. Sibling overlay giữ nguyên vị trí cây React của `children`.
- **Alternatives considered**: Bọc `<Suspense fallback={children}>` quanh `<PeekingReindeerOverlay>{children}</PeekingReindeerOverlay>` (vẫn remount `children` khi lazy resolve).

## D5. Tách Context state/hook theo pattern `features/auth`

- **Decision**: Tách `context/seasonalThemeContextState.ts` (chứa `SeasonalThemeContext` và `useSeasonalTheme()`) khỏi `context/SeasonalThemeContext.tsx` (chỉ export `SeasonalThemeProvider`).
- **Rationale**: Đồng bộ hoàn toàn với `frontend/src/features/auth/context/authContextState.ts`, đáp ứng rule `react-refresh/only-export-components` mà không cần `eslint-disable`.
- **Alternatives considered**: Giữ chung 1 file với `eslint-disable` (bị review PR #50 nhắc).

## D6. Khôi phục favicon & icon PWA mặc định, gỡ 3 ảnh screenshot khỏi HEAD

- **Decision**: Khôi phục `frontend/index.html` về `<link rel="icon" type="image/jpeg" href="/logo.jpg" />`, sao chép `public/icons/default/icon-{192,512}x*.png` đè lại `public/icons/icon-{192,512}x*.png` rồi xóa `public/icons/default/`, giữ `public/logo-christmas.svg` cho đổi favicon động runtime, và `git rm` 3 file PNG trong `specs/074-christmas-ui-theme/screenshots/`.
- **Rationale**: Icon PWA cài lên thiết bị và favicon trước khi JS chạy không còn bị kẹt giao diện Noel quanh năm; các link ảnh trong mô tả PR #50/#51 ghim theo SHA `77f8f9a` nên không bị hỏng khi gỡ khỏi HEAD.
- **Alternatives considered**: Viết lại lịch sử git để xóa PNG (không cần thiết, quá rủi ro).

## D7. Kiểm chứng không tải tài nguyên ngoài mùa dưới Vite dev server

- **Decision**: Trong Playwright E2E (đang chạy `npm run dev` theo `playwright.config.ts`), kiểm tra ngoài mùa xác nhận không có network request nào khớp `/themes/christmas/` hoặc `christmas.css`; việc gom chunk production được xác minh riêng qua `npm run build` và kiểm tra `frontend/dist/assets/`.
- **Rationale**: Vite dev server phục vụ từng module ES riêng lẻ thay vì bundle chunk nên không thể tìm tên chunk băm trong dev mode; tách 2 phép kiểm chứng giúp test nhanh, chính xác và không phải sửa `playwright.config.ts`.
