# Specification Quality Checklist: Nghiệp vụ Thống kê Hoạt động Tháng & Tính toán Danh hiệu Thành viên

**Purpose**: Đánh giá chất lượng và mức độ đầy đủ của đặc tả nghiệp vụ trước khi bước vào giai đoạn lập kế hoạch (`/speckit-plan`) và phân rã task (`/speckit-tasks`).
**Created**: 2026-12-21
**Updated**: 2026-12-21 (đã chốt toàn bộ 3 điểm làm rõ)
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] Không chứa chi tiết cài đặt thừa thãi (framework, thư viện UI, tên hàm nội bộ) trong phần User Stories & Success Criteria
- [x] Tập trung vào giá trị nghiệp vụ và nhu cầu của quản trị viên & thành viên CLB
- [x] Viết rõ ràng, dễ đối chiếu với các bên liên quan phi kỹ thuật (Ban chủ nhiệm CLB)
- [x] Hoàn thành đầy đủ các mục bắt buộc (User Scenarios, Edge Cases, Requirements, Key Entities, Success Criteria, Assumptions)

## Requirement Completeness

- [x] Không còn mục `[NEEDS CLARIFICATION]` chưa được chốt (FR-005, FR-006, FR-008 đã được chốt trong mục Clarifications ngày 2026-12-21)
- [x] Các yêu cầu chức năng có thể kiểm thử và không mơ hồ
- [x] Tiêu chí thành công (SC-001..SC-005) đo lường được và độc lập công nghệ
- [x] Đã xác định rõ các kịch bản biên (múi giờ `Asia/Ho_Chi_Minh`, check-out thiếu/ngược, hoàn tác điểm, gỡ phạt vi phạm, ngưỡng biên `30` điểm và `3` vi phạm, thành viên mới/ngưng hoạt động)
- [x] Phạm vi phân quyền (`report:read_all`) và ranh giới dữ liệu nguồn (SSOT) đã được xác định

## Feature Readiness

- [x] Mọi User Story đều có mức ưu tiên (P1/P2), lý do ưu tiên, cách test độc lập và Acceptance Scenarios theo định dạng Given/When/Then
- [x] Các thực thể nghiệp vụ chính và quan hệ nguồn dữ liệu đã được mô tả rõ
- [x] Đủ điều kiện chuyển sang trạng thái `Clarified & Ready for Planning`

## Notes

- **FR-005 (Đã chốt)**: Chỉ đọc tổng điểm ròng đang có trong sổ cái `bonus_points`, không tự động quy đổi giờ sinh hoạt sang điểm cộng.
- **FR-006 (Đã chốt)**: Tất cả vi phạm `CHARGE` đang hiệu lực đều cộng vào `violation_count` và trừ điểm trực tiếp vào `total_score` (`MEETING_ABSENCE: -5`, `HOMEWORK_OVERDUE: -3`, `DUTY_OVERDUE: -3`, `MEETING_LATE: -2`, `MEETING_EVAL_OVERDUE: -2`, `MANUAL` / `LEGACY_IMPORT` / khác: `-2`).
- **FR-008 (Đã chốt)**: Bổ sung worker cron `00:05` ngày `1` hàng tháng (`Asia/Ho_Chi_Minh`, khóa leader idempotent) tự động chốt thống kê & danh hiệu tháng trước kèm gửi thông báo cho thành viên và tổng hợp lên Discord.
