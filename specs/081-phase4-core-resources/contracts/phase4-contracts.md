# Hợp đồng Giao diện & API (Phase 1): PHA 4 (`meeting`, `homework`, `duty`)

**Feature**: `081-phase4-core-resources` | **Date**: 2026-12-16

---

## 1. Module Public Contracts (`contracts.py`)

### Mở rộng nhỏ ở `app/user/contracts.py` (Tier 1)
- Bổ sung vào `UserQueryPort`:
  - `get_summary_by_card_code(card_code: str) -> UserSummaryDto | None` (phục vụ điểm danh thẻ ESP32 trong `meeting` mà không import nội bộ `user`).

### `app/meeting/contracts.py` (Tier 4 — Giữ nguyên hợp đồng Pha 1)
- **`MeetingQueryPort`**: `get_meeting_summary`, `get_participant_enrollment`, `list_upcoming_for_actor`.
- **`MeetingEnrollmentPort`**: `enroll_trainee`, `cancel_trainee_enrollment`, `transfer_trainee`, `revert_transfer`, `mark_excused_absence`, `revoke_excused_absence`, `set_excused_late_arrival`, `clear_excused_late_arrival`.
- **Events**: `MeetingCreatedEvent`, `MeetingScheduleUpdatedEvent`, `TraineeEnrolledInMeetingEvent`, `TraineeTransferredMeetingEvent`, `ParticipantCheckedInEvent`, `ParticipantUnexcusedAbsenceDetectedEvent`, `ParticipantUnexcusedLateDetectedEvent`, `MeetingEvaluationOverdueDetectedEvent`.

### `app/homework/contracts.py` (Tier 4 — Giữ nguyên hợp đồng Pha 1)
- **`HomeworkQueryPort`**: `get_homework_for_user`, `list_unsubmitted_for_actor`.
- **`HomeworkDeadlinePort`**: `extend_assignee_deadline`, `restore_assignee_deadline`.
- **Events**: `HomeworkAssignedEvent`, `HomeworkGradedEvent`, `HomeworkOverdueDetectedEvent`.

### `app/duty/contracts.py` (Tier 5 — Giữ nguyên hợp đồng Pha 1)
- **`DutyQueryPort`**: `get_active_duties_by_meeting`, `list_duties_for_actor`.
- **Events**: `DutyScheduledEvent`, `DutyEvidenceSubmittedEvent`, `DutyOverdueDetectedEvent`.

---

## 2. REST API Endpoints (Gắn trên `app/main.py` với prefix `/api/v1`)

### A. `meeting` (`/api/v1/meetings`)
- **Meeting CRUD & Seats**: `GET /meetings`, `GET /meetings/available-seats` (tự tính 100% nội bộ), `GET /meetings/capacity`, `GET /meetings/{meeting_id}`, `POST /meetings`, `PUT /meetings/{meeting_id}`, `DELETE /meetings/{meeting_id}`, `GET /meetings/sse` (real-time attendance stream).
- **Attendance**: `POST /meetings/{meeting_id}/check-in`, `POST /meetings/check-in-card` (ESP32 idempotent), `POST /meetings/{meeting_id}/check-out`, `POST /meetings/{meeting_id}/batch-check-in`, `PUT /meetings/{meeting_id}/participants/{user_id}/status`.
- **Evaluations**: `POST /meetings/{meeting_id}/evaluations`, `GET /meetings/{meeting_id}/evaluations/summary`, `GET /meetings/{meeting_id}/evaluations/me`, `POST /meetings/{meeting_id}/overall-evaluation`, `GET /meetings/{meeting_id}/overall-evaluation`.

### B. `homework` (`/api/v1/homeworks`)
- **CRUD & Assignment**: `GET /homeworks`, `GET /homeworks/{homework_id}`, `POST /homeworks`, `PUT /homeworks/{homework_id}`, `DELETE /homeworks/{homework_id}`.
- **Trainee & Submissions**: `GET /homeworks/me`, `GET /homeworks/me/{homework_id}`, `GET /homeworks/me/unsubmitted`, `POST /homeworks/{homework_id}/submissions`, `GET /homeworks/{homework_id}/submission-status`, `GET /homeworks/users/{user_id}/submissions`, `GET /homeworks/reports/unsubmitted`.
- **Sync & Rescan**: `POST /homeworks/{homework_id}/sync`, `POST /homeworks/me/sync-unsubmitted`, `POST /homeworks/rescan-all`, `POST /homeworks/backfill-exercises`.

### C. `duty` (`/api/v1/duties`)
- **Queries**: `GET /duties`, `GET /duties/my`, `GET /duties/{duty_id}`, `GET /duties/active-by-meeting/{meeting_id}`.
- **Commands**: `POST /duties`, `POST /duties/toggle-schedule`, `PUT /duties/{duty_id}`, `DELETE /duties/{duty_id}`, `POST /duties/{duty_id}/evidence`, `POST /duties/{duty_id}/approve`, `POST /duties/{duty_id}/reject`, `POST /duties/check-overdue`.

---

## 3. Outbox Consumers & Cron Jobs trên Worker (`app/worker/main.py`)

| Loại | Tên / Event Type | Handler | Hành động |
|---|---|---|---|
| Outbox Consumer | `meeting.trainee_enrolled.v1` | `OnTraineeEnrolledDutyHandler` | Kiểm tra lịch trực của `meeting_id`, gửi nhắc trực nhật phòng Lab cho học viên mới qua `AsyncNotificationDispatcher` |
| Outbox Consumer | `meeting.schedule_updated.v1` | `OnMeetingScheduleUpdatedDutyHandler` | Cập nhật ngày/giờ lịch trực liên kết `meeting_id` (nếu có) và gửi thông báo cập nhật |
| Outbox Consumer | `meeting.created.v1` / `homework.assigned.v1` / `duty.scheduled.v1` | Notification Handlers | Gửi thông báo bất đồng bộ qua `AsyncNotificationDispatcher` |
| Leader Cron Job | `meeting_attendance_end_of_day` | `CheckMeetingAttendanceCommandHandler` | Phát hiện vắng/trễ không phép $\rightarrow$ ghi Outbox |
| Leader Cron Job | `meeting_evaluation_overdue` | `CheckEvaluationDeadlineCommandHandler` | Phát hiện quá hạn đánh giá 24h $\rightarrow$ ghi Outbox |
| Leader Cron Job | `homework_overdue_scan` | `CheckOverdueHomeworkCommandHandler` | Phát hiện quá hạn nộp bài $\rightarrow$ ghi Outbox |
| Leader Cron Job | `duty_overdue_scan` | `CheckOverdueDutiesCommandHandler` | Phát hiện quá hạn trực nhật $\rightarrow$ ghi Outbox |
