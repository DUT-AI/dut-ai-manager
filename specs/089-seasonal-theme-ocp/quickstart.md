# Quickstart Validation Guide: Tái cấu trúc `seasonal-theme` theo OCP

## 1. Điều kiện tiên quyết
- Node.js 20+, đã cài dependencies trong `frontend/node_modules`.
- Google Chrome có sẵn trên máy nếu chạy Playwright bằng system Chrome channel.

## 2. Kiểm tra Lint & Production Build (kèm tách chunk)

```bash
cd frontend && npm run lint && npm run build
```

Kỳ vọng:
- ESLint: 0 error, 0 warning.
- Build thành công, sinh **chunk JS riêng** và **chunk CSS riêng** cho gói Noel trong `frontend/dist/assets/`.
- File `frontend/dist/assets/index-*.js` và `index-*.css` không chứa chuỗi đặc thù Noel:

```bash
grep -lE "ChristmasRobotLogo|WinterCabinDioramaCard|seasonal-sleigh-fly|seasonal-twinkle" frontend/dist/assets/index-*.js frontend/dist/assets/index-*.css || echo "CLEAN: main bundle has zero Christmas code/CSS"
```

## 3. Kiểm tra tĩnh ranh giới OCP, `eslint-disable` & vệ sinh repo

```bash
# 1. Không còn eslint-disable trong seasonal-theme
grep -rn "eslint-disable" frontend/src/features/seasonal-theme/ || echo "CLEAN: no eslint-disable"

# 2. Không rò rỉ tên đặc thù Noel ra 6 file core và barrel công khai
grep -rnE "Christmas|isChristmasActive|snowMode|WinterCabin|WavingSnowman|PeekingReindeer|SantaHat|LoginWreath|LoginWinter|FestiveGreeting" \
  frontend/src/App.tsx \
  frontend/src/components/MainLayout/Header.tsx \
  frontend/src/pages/DashboardPage.tsx \
  frontend/src/pages/HomePage.tsx \
  frontend/src/features/auth/pages/LoginPage.tsx \
  frontend/src/features/chatbot/components/FloatingChatButton.tsx \
  frontend/src/features/seasonal-theme/index.ts || echo "CLEAN: zero Christmas coupling"

# 3. Favicon mặc định, không còn icons/default/ và screenshots/
grep -n 'rel="icon"' frontend/index.html
test ! -d frontend/public/icons/default && echo "CLEAN: default backup folder removed"
test ! -d specs/074-christmas-ui-theme/screenshots && echo "CLEAN: PR #50 screenshots removed"
```

## 4. Chạy Playwright E2E

```bash
cd frontend && npx playwright test e2e/christmas-theme.spec.ts
```

*(Trên máy không có bundled `chromium_headless_shell`, dùng config tạm trỏ `channel: 'chrome'`.)*

Kỳ vọng tất cả kịch bản đều PASS, bao gồm:
- Toàn bộ kịch bản Giáng sinh (đếm ngược, 24/12, 25/12, cuối năm, chuyển chế độ hiệu ứng `full -> header -> off`, miễn trừ `/dashboard/robot/*`, `prefers-reduced-motion`, mobile header `375×812`).
- Tương thích ngược: đặt sẵn `dutai_christmas_snow_mode = 'header'` → app đọc đúng `'header'`, khi bấm toggle sẽ ghi vào `dutai_seasonal_effect_mode`.
- Ngoài mùa (`2026-06-15`): không có network request nào khớp `/themes/christmas/` hoặc `christmas.css`, không có DOM Noel, `<link rel="icon">` giữ `/logo.jpg`.

## 5. Xem nhanh thủ công trên trình duyệt

```bash
# Trong mùa (ép bật Christmas)
cd frontend && VITE_SEASONAL_THEME=christmas npm run dev

# Ngoài mùa (tắt hoàn toàn)
cd frontend && VITE_SEASONAL_THEME=off npm run dev
```

Tham chiếu chi tiết: [data-model.md](./data-model.md), [contracts/seasonal-theme-contracts.md](./contracts/seasonal-theme-contracts.md).
