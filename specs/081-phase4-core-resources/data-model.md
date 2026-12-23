# Mô hình Dữ liệu (Phase 1): PHA 4 — `meeting`, `homework`, `duty`

**Feature**: `081-phase4-core-resources` | **Date**: 2026-12-16

> Lưu ý: Không tạo Alembic migration mới ở Pha 4 — lược đồ đã sẵn sàng sau Pha 1 (`051_meeting_self_roster_v2` đã thêm `meetings.version`, `meeting_participants.has_excused_absence`, `meeting_participants.excused_late_until` và index `ix_meeting_participants_seat_calc`).

---

## 1. Module `meeting` (Tier 4 — `depends_on: ["user", "team"]`)

### Aggregate Root & Entities
- **`Meeting(AggregateRoot[int])`** (`app/meeting/domain/meeting.py`):
  - `id: int | None`, `title: str`, `description: str | None`, `location: str | None`
  - `start_time: datetime` (UTC), `end_time: datetime` (UTC)
  - `max_seats: int`, `require_check_in: bool`, `version: int = 1`
  - `participants: list[MeetingParticipant]`
  - Hành vi miền (SSOT):
    - `available_seats() -> int`: đếm `TRAINEE` đang hoạt động có `has_excused_absence == False`, trả `max(0, max_seats - occupied)`.
    - `enroll_trainee(user_id, source)`: kiểm tra trùng lặp, kiểm tra `available_seats() > 0` (ném `CapacityExceededError` nếu hết chỗ), tăng `version`, ghi `TraineeEnrolledInMeetingEvent`.
    - `cancel_trainee_enrollment(user_id)`: gỡ/hủy ghi danh, tăng `version`.
    - `mark_excused_absence(user_id)` / `revoke_excused_absence(user_id)`: bật/tắt `has_excused_absence` (giải phóng hoặc chiếm lại ghế có kiểm tra sức chứa), tăng `version`.
    - `set_excused_late_arrival(user_id, expected_arrival_at)` / `clear_excused_late_arrival(user_id)`: cập nhật `excused_late_until`.
    - `check_in(user_id, checked_in_at, idempotency_key)`: tính `punctuality_status` dựa trên `start_time` và `excused_late_until`, lũy đẳng theo khóa/trạng thái, ghi `ParticipantCheckedInEvent`.
    - `update_schedule(title, start_time, end_time, ...)`: cập nhật lịch, tăng `version`, ghi `MeetingScheduleUpdatedEvent`.
- **`MeetingParticipant`** (`meeting_participants`): `meeting_id`, `user_id`, `role`, `attendance_status`, `punctuality_status`, `has_excused_absence`, `excused_late_until`, `check_in_time`, `check_out_time`, `idempotency_key`.
- **`MeetingEvaluation` & `MeetingOverallEvaluation`**: Giữ nguyên các thuộc tính đánh giá hiện hành, tách thuần domain.

### ORM Models (Isolated)
- `MeetingModel` (`meetings`), `MeetingParticipantModel` (`meeting_participants`), `MeetingEvaluationModel`, `MeetingOverallEvaluationModel`: **XÓA** `from app.user.infrastructure.model import UserModel` và mọi `relationship("UserModel")`.

---

## 2. Module `homework` (Tier 4 — `depends_on: ["user", "team"]`)

### Aggregate Root & Entities
- **`Homework(AggregateRoot[int])`** (`app/homework/domain/entity.py`):
  - `id: int | None`, `title: str`, `description: str | None`, `default_deadline: datetime` (UTC)
  - `exercises: list[HomeworkExercise]` (coding/game metadata)
  - `assignees: list[HomeworkAssignee]` (mỗi assignee có `user_id`, `deadline: datetime` riêng)
  - Hành vi miền (SSOT):
    - `assign_users(user_ids, deadline)`: tạo danh sách assignee, ghi `HomeworkAssignedEvent`.
    - `extend_assignee_deadline(user_id, new_deadline)` / `restore_assignee_deadline(user_id, restored_deadline)`: cập nhật hạn nộp của riêng `user_id` (ném `EntityNotFoundError` nếu không phải assignee, `ValidationDomainError` nếu hạn mới không hợp lệ).
    - `evaluate_submissions(user_id, submissions)`: nguồn chân lý duy nhất đánh giá trạng thái hoàn thành (`is_submitted`, `uncompleted_items`).
- **`HomeworkSubmission`** (`homework_submissions`): lưu bài nộp kèm `SubmissionDetailsJSON` TypeDecorator định kiểu mạnh (Coding/Game), điểm số & nhận xét (khi chấm điểm ghi `HomeworkGradedEvent`).

### ORM Models (Isolated)
- `HomeworkModel`, `HomeworkExerciseModel`, `HomeworkAssigneeModel`, `HomeworkSubmissionModel`: Cô lập hoàn toàn, không import `UserModel` hay `TeamModel`; dùng `TypeDecorator` cho cột JSON.

---

## 3. Module `duty` (Tier 5 — `depends_on: ["user", "team", "meeting"]`)

### Aggregate Root & Value Objects
- **`CleaningDuty(AggregateRoot[int])`** (`app/duty/domain/entity.py`):
  - `id: int | None`, `duty_date: date`, `start_time: time | None`, `end_time: time | None`
  - `team_ids: list[int]`, `meeting_id: int | None`, `status: DutyStatus`
  - `responsible_ids: list[int]`, `random_round: int`
  - `checklist: list[DutyChecklistItem]` (Value Object bất biến `ConfigDict(frozen=True)`)
  - `note: str | None`, `evidence_image_urls: list[str]`, `submitted_by: int | None`, `submitted_at: datetime | None`, `approved_by`, `rejected_by`, `rejection_reason`
  - Hành vi miền:
    - `schedule(...)` $\rightarrow$ ghi `DutyScheduledEvent`.
    - `submit_evidence(submitted_by, evidence_urls, checklist, note)` $\rightarrow$ chuyển trạng thái, ghi `DutyEvidenceSubmittedEvent`.
    - `approve(actor_id)` / `reject(actor_id, reason)`.
    - `mark_overdue(occurred_at, reason)` $\rightarrow$ ghi `DutyOverdueDetectedEvent`.

### ORM Model (Isolated)
- **`CleaningDutyModel`** (`cleaning_duties`):
  - **XÓA** `relationship("Meeting")` và `relationship("UserModel")`.
  - Thay `checklist: Mapped[list[dict]]` bằng `Mapped[list[DutyChecklistItem]]` dùng `DutyChecklistJSON(TypeDecorator)`.
  - Thông tin `meeting_title`, `team_names`, `submitter_name` được chiếu/làm giàu tại QueryHandler qua `MeetingQueryPort`, `TeamQueryPort`, và `UserQueryPort`.
