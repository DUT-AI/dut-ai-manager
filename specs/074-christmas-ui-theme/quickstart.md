# Quickstart Validation Guide: Trang Trí Giao Diện Giáng Sinh (Web & PWA)

**Feature**: `074-christmas-ui-theme` | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

Tài liệu này hướng dẫn cách chạy thử, kiểm tra tự động và xác thực thủ công toàn bộ 5 User Stories trước khi bàn giao.

---

## 1. Điều kiện tiên quyết

- Node.js >= 20 và đã cài dependencies trong `frontend/` (`npm install`).
- Tham chiếu thiết kế & hợp đồng:
  - Đặc tả: [spec.md](./spec.md)
  - Mô hình dữ liệu & trạng thái: [data-model.md](./data-model.md)
  - Hợp đồng giao diện & assets: [contracts/ui-contracts.md](./contracts/ui-contracts.md)

---

## 2. Chạy ứng dụng với 3 chế độ cấu hình toàn hệ thống

Tại thư mục `frontend/`, khởi động dev server kèm biến môi trường `VITE_SEASONAL_THEME`:

```bash
# 1. Bắt buộc bật (kiểm duyệt giao diện Noel bất kể ngày hiện tại)
cd frontend && VITE_SEASONAL_THEME=christmas npm run dev

# 2. Tự động theo lịch Việt Nam (01/12 - 02/01)
cd frontend && VITE_SEASONAL_THEME=auto npm run dev

# 3. Bắt buộc tắt (xác nhận hoàn nguyên 100% giao diện gốc)
cd frontend && VITE_SEASONAL_THEME=off npm run dev
```

*(Hoặc cấu hình `VITE_SEASONAL_THEME=...` trực tiếp trong file `.env` ở thư mục gốc repo.)*

---

## 3. Lệnh kiểm tra chất lượng & Build bắt buộc

```bash
cd frontend && npm run lint && npm run build
```

Kết quả mong đợi: `eslint` không có lỗi mới và `tsc -b && vite build` biên dịch thành công 0 lỗi.

Để chạy bộ kiểm thử E2E Playwright (sau khi đã có dev server chạy ở `http://localhost:5173`):

```bash
cd frontend && npx playwright test e2e/christmas-theme.spec.ts
```

---

## 4. Kịch bản xác thực End-to-End

| # | Kịch bản | Bao phủ | Kết quả mong đợi |
|---|---|---|---|
| 1 | Mở `/login` và `/dashboard` khi `VITE_SEASONAL_THEME=christmas` | US1, FR-001 | Favicon tab trình duyệt đổi sang `/logo-christmas.svg`; logo Header và logo tròn Login hiển thị robot Noel sắc nét; kiểm tra ảnh `public/icons/icon-192x192.png` và `icon-512x512.png` đúng robot Noel. |
| 2 | Quan sát `Header` và bấm nút bông tuyết `❄️` 3 lần liên tiếp | US2, FR-002, FR-003, SC-002 | Thấy dây đèn thở dịu & xe trượt tuyết lướt ngang. Chu kỳ: **Toàn trang nhẹ → Chỉ trong thanh tiêu đề → Tắt hiệu ứng → Toàn trang nhẹ**. Tải lại trang vẫn giữ đúng chế độ đã chọn. |
| 3 | Thao tác bấm nút, lọc dữ liệu, cuộn bảng và nhập liệu khi tuyết đang rơi | US2, FR-004, SC-001 | Toàn bộ thao tác mượt mà, không bị canvas chặn click hay gây bấm nhầm. |
| 4 | Bật `reducedMotion: 'reduce'` (trong DevTools hoặc Playwright) với storage trống | US2, FR-005, SC-006 | Mặc định `snowMode` là `'off'`, đèn/xe trượt tuyết/khói/vẫy tay dừng chuyển động lặp. |
| 5 | Kiểm tra thẻ tiểu cảnh đáy Sidebar trên cả Desktop (`1280px`) và Mobile Drawer (`375px`) | US3, FR-006, FR-007, SC-004 | Hiển thị đủ nhà gỗ, khói nhẹ, 2 cây thông, trăng khuyết, robot Noel và nhãn `ONLINE`. Dùng đồng hồ giả lập (`page.clock` / DevTools) kiểm tra đủ 4 mốc giờ VN: `23/12` → `"Còn 2 ngày tới Noel"`, `24/12` → `"Đêm Giáng sinh an lành"`, `25/12` → `"Chúc mừng Giáng sinh!"`, `28/12` → `"Chúc mừng năm mới!"`. |
| 6 | Tương tác nhân vật trên `/dashboard` và `/login` | US4, FR-008, FR-009, FR-010 | Thẻ `Tổng kết tháng` có Rudolph ló đầu (hover mũi đỏ sáng, không che chữ/số). Nút Chat đội mũ Noel; bấm người tuyết luân phiên hiện các lời chúc rồi ẩn; mở khung chat tự ẩn bong bóng người tuyết. `/login` có vòng nguyệt quế góc trên trái card và đồi tuyết góc dưới phải trên desktop. |
| 7 | Kiểm tra responsive ở `375×812`, `768×1024`, `1280×720` | US4, FR-012, SC-003 | Không xuất hiện thanh cuộn ngang (`scrollWidth <= clientWidth`), không nhân vật nào che nút bấm hay dữ liệu. |
| 8 | Mở `/dashboard/robot` khi chủ đề đang bật | US5, FR-012 | Không có tuyết rơi, không đèn, không nhân vật trang trí trên màn hình điểm danh Robot. |
| 9 | Chạy lại với `VITE_SEASONAL_THEME=off` và `auto` (ngày `15/06/2027`) | US5, FR-011, SC-005 | Giao diện hoàn nguyên sạch sẽ về bản gốc (`logo.jpg`, không đèn, không tuyết, hộp `ONLINE` mặc định, không nhân vật). |
| 10 | Chuyển sang tab trình duyệt khác rồi quay lại | Edge Case | Vòng lặp animation tạm dừng khi tab ẩn và chạy tiếp mượt mà khi tab hiển thị. |
