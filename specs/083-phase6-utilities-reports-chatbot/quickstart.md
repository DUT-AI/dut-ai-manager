# Hướng dẫn Kiểm định Nhanh (Quickstart): PHA 6 (Hoàn tất 16/16 Modules)

**Feature**: `083-phase6-utilities-reports-chatbot` | **Date**: 2026-12-19

## 1. Kiểm định Hàng rào Kiến trúc & Hiến pháp v1.15.0 trên Toàn bộ 16/16 Modules (Exit Gate 1)
Chạy từ thư mục `backend/`:
```bash
# Kiểm tra toàn bộ 16/16 module trên tach.toml (0 vi phạm DAG, 0 rò rỉ framework)
.venv/bin/pytest tests/architecture/ tests/unit/architecture/ -v

# Kiểm tra lint toàn bộ backend/app/
.venv/bin/ruff check app/ tests/integration/phase6

# Kiểm tra kiểu tĩnh toàn bộ 16/16 modules + core + shared + worker
.venv/bin/ty check app/core app/shared/infrastructure/unit_of_work.py app/shared/providers.py app/user app/rbac app/team app/auth app/meeting app/homework app/duty app/permission_request app/violation app/bonus_point app/zalo app/billing app/expense app/reminder app/report app/chatbot app/worker

# Kiểm tra tuyệt đối 0 # noqa, hasattr, getattr, type: ignore trong Pha 6
grep -rnE "(# noqa|hasattr\(|getattr\(|type: ignore)" app/zalo app/billing app/expense app/reminder app/report app/chatbot || echo "CLEAN"
```

## 2. Kiểm định Tích hợp trên PostgreSQL thật (Exit Gate 2)
```bash
cd backend
POSTGRES_SERVER=127.0.0.1 .venv/bin/pytest tests/integration/phase6/ -v
```
Các kịch bản bắt buộc phải xanh 100% (`0 skipped`):
1. **Zalo, Billing & Expense**:
   - Liên kết Zalo Bot bind code qua `UserZaloLinkPort`, gọi `ZaloMessagingPort.send_plain_text_to_user`.
   - Tạo hóa đơn lấy vi phạm từ `ViolationQueryPort`, gọi SePay webhook 2 lần cùng `transaction_id` $\rightarrow$ chỉ thanh toán và phát `InvoicePaidEvent` đúng 1 lần.
   - Tạo/duyệt khoản chi `expense` $\rightarrow$ `ExpenseQueryPort.get_total_expenses` trả tổng chính xác.
2. **Reminder & Report (Pure CQRS)**:
   - Tạo & đánh dấu đọc thông báo In-App, chạy `ScanAndSendRemindersCommandHandler` 2 lần liên tiếp $\rightarrow$ không gửi spam trùng lặp.
   - Gọi `ReportQueryPort.get_member_monthly_summary` & `get_monthly_leaderboard` $\rightarrow$ số liệu khớp 100% với sổ cái và buổi họp; chặn truy cập trái phép bằng `ForbiddenError`.
3. **Chatbot Principal-Scoped ReAct Agent**:
   - Chạy `SendChatMessageCommandHandler` với mock LLM client gọi tool tra cứu $\rightarrow$ lưu session & messages trong `AsyncUnitOfWork`, stream sự kiện đúng chuẩn.
   - Kiểm chứng người dùng thường gọi tool tra cứu dữ liệu của `user_id` khác bị `AuthPrincipal` chặn an toàn (không rò rỉ dữ liệu).
