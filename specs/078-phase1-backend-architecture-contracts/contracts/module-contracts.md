# Hợp Đồng Ranh Giới 16 Modules & Cấu Hình DAG (Pha 1)

**Feature**: `078-phase1-backend-architecture-contracts` | **Date**: 2026-12-16

> **Luật Bất Biến (Enforced Architecture Rules)**:
> 1. Mỗi module `M` trong 16 modules chỉ mở duy nhất **1 tệp giao diện công khai**: `backend/app/<M>/contracts.py`.
> 2. Module `A` **CHỈ** được phép import từ `app.<B>.contracts` khi và chỉ khi `B` nằm trong danh sách `depends_on` của `A` và `tier_rank(A) > tier_rank(B)`.
> 3. Cấm tuyệt đối mọi tệp `contracts.py` import từ `fastapi`, `sqlalchemy`, hay bất kỳ gói `.infrastructure.` hoặc `.application.` nào. Tất cả DTOs trong `contracts.py` là Pydantic `BaseModel` với `ConfigDict(frozen=True)`, Ports là `typing.Protocol`, Events kế thừa `DomainEvent` (`frozen=True`).
> 4. Mọi phương thức Port trong `contracts.py` đều khai báo `async def` để khớp 100% với nền tảng Full Async từ Pha 2 trở đi.

---

## 1. Biểu Đồ Phân Tầng DAG 10 Bậc (0 Vòng Lặp)

```mermaid
flowchart TD
    subgraph T1["Tầng 1: Định danh & Tổ chức"]
        U["[Bậc 1] user"]
        R["[Bậc 2] rbac"]
        TM["[Bậc 2] team"]
        AU["[Bậc 3] auth"]
    end

    subgraph T2["Tầng 2: Tài nguyên Nghiệp vụ Gốc"]
        MT["[Bậc 4] meeting"]
        HW["[Bậc 4] homework"]
        DT["[Bậc 5] duty"]
    end

    subgraph T3["Tầng 3: Quy trình & Sổ cái"]
        PR["[Bậc 6] permission_request"]
        VL["[Bậc 7] violation"]
        BP["[Bậc 7] bonus_point"]
    end

    subgraph T4["Tầng 4: Tiện ích, Tài chính, Báo cáo & AI"]
        ZL["[Bậc 8] zalo"]
        BL["[Bậc 8] billing"]
        EX["[Bậc 8] expense"]
        RM["[Bậc 9] reminder"]
        RP["[Bậc 9] report"]
        CB["[Bậc 10] chatbot"]
    end

    R --> U
    TM --> U
    AU --> U
    AU --> R

    MT --> U
    MT --> TM
    HW --> U
    HW --> TM
    DT --> U
    DT --> TM
    DT --> MT

    PR --> U
    PR --> MT
    PR --> HW

    VL --> U
    VL --> MT
    VL --> HW
    VL --> DT
    VL --> PR

    BP --> U
    BP --> MT
    BP --> HW
    BP --> DT

    ZL --> U
    BL --> U
    BL --> TM
    BL --> VL
    EX --> U
    EX --> TM

    RM --> U
    RM --> TM
    RM --> MT
    RM --> HW
    RM --> DT
    RM --> PR
    RM --> VL
    RM --> BP
    RM --> BL
    RM --> ZL

    RP --> U
    RP --> TM
    RP --> MT
    RP --> HW
    RP --> PR
    RP --> VL
    RP --> BP
    RP --> BL
    RP --> EX

    CB --> U
    CB --> MT
    CB --> HW
    CB --> DT
    CB --> PR
    CB --> VL
    CB --> BP
    CB --> BL
    CB --> RP
```

---

## 2. Đặc Tả Chi Tiết 16 Tệp `app/<module>/contracts.py`

### 2.1. `app/user/contracts.py` (Bậc 1 — `depends_on: []`)
- **DTOs**:
  - `UserSummaryDto(id: int, name: str, email: str, avatar_url: str | None, timezone: str, is_active: bool)`
  - `UserContactDto(id: int, name: str, email: str, discord_id: str | None, zalo_id: str | None, timezone: str, is_active: bool)`
- **Ports (`Protocol`)**:
  - `UserQueryPort`:
    - `async def get_summary(self, user_id: int) -> UserSummaryDto | None`
    - `async def get_summaries_by_ids(self, user_ids: Sequence[int]) -> dict[int, UserSummaryDto]`
    - `async def get_contact(self, user_id: int) -> UserContactDto | None`
    - `async def list_active_user_ids(self) -> list[int]`
- **Integration Events**:
  - `UserRegisteredEvent(user_id: int, email: str, name: str)`
  - `UserDeactivatedEvent(user_id: int)`
  - `UserTimezoneUpdatedEvent(user_id: int, timezone: str)`

### 2.2. `app/rbac/contracts.py` (Bậc 2 — `depends_on: ["user"]`)
- **DTOs**:
  - `RoleSummaryDto(id: int, name: str, code: str)`
  - `ActorAuthorizationDto(user_id: int, role_names: tuple[str, ...], permissions: frozenset[str])`
  - `ApiKeyPrincipalDto(key_id: int, name: str, role_names: tuple[str, ...], permissions: frozenset[str])`
- **Ports (`Protocol`)**:
  - `RbacQueryPort`:
    - `async def get_user_authorization(self, user_id: int) -> ActorAuthorizationDto`
    - `async def verify_api_key(self, raw_api_key: str) -> ApiKeyPrincipalDto | None`
  - `RbacAssignmentPort`:
    - `async def assign_default_role(self, user_id: int) -> None`

### 2.3. `app/team/contracts.py` (Bậc 2 — `depends_on: ["user"]`)
- **DTOs**:
  - `TeamSummaryDto(id: int, team_name: str, leader_id: int | None, member_ids: tuple[int, ...])`
- **Ports (`Protocol`)**:
  - `TeamQueryPort`:
    - `async def get_team(self, team_id: int) -> TeamSummaryDto | None`
    - `async def get_teams_by_ids(self, team_ids: Sequence[int]) -> dict[int, TeamSummaryDto]`
    - `async def get_user_team_ids(self, user_id: int) -> list[int]`

### 2.4. `app/auth/contracts.py` (Bậc 3 — `depends_on: ["user", "rbac"]`)
- **DTOs**:
  - `AuthenticatedSessionDto(principal: AuthPrincipal, access_token: str, refresh_token: str)`
- **Ports (`Protocol`)**:
  - `TokenVerifierPort`:
    - `async def resolve_principal_from_token(self, access_token: str) -> AuthPrincipal | None`
- **Integration Events**:
  - `AccountCreatedEvent(user_id: int, email: str, temporary_password: str | None)`
  - `PasswordResetRequestedEvent(user_id: int, email: str, reset_token: str, expires_at: datetime)`

### 2.5. `app/meeting/contracts.py` (Bậc 4 — `depends_on: ["user", "team"]`)
- **DTOs**:
  - `MeetingSummaryDto(id: int, title: str, start_time: datetime, end_time: datetime, max_seats: int, available_seats: int, require_check_in: bool)`
  - `ParticipantEnrollmentDto(meeting_id: int, user_id: int, role: str, attendance_status: str, punctuality_status: str, has_excused_absence: bool, excused_late_until: datetime | None)`
- **Ports (`Protocol`)**:
  - `MeetingQueryPort`:
    - `async def get_meeting_summary(self, meeting_id: int) -> MeetingSummaryDto | None`
    - `async def get_participant_enrollment(self, meeting_id: int, user_id: int) -> ParticipantEnrollmentDto | None`
    - `async def list_upcoming_for_actor(self, principal: AuthPrincipal, from_time: datetime) -> list[MeetingSummaryDto]`
  - `MeetingEnrollmentPort` *(Thay thế toàn bộ việc `permission_request` chọc vào `MeetingRepository` & `ParticipantRepository`)*:
    - `async def enroll_trainee(self, meeting_id: int, user_id: int, actor: AuthPrincipal) -> ParticipantEnrollmentDto`
    - `async def cancel_trainee_enrollment(self, meeting_id: int, user_id: int, actor: AuthPrincipal) -> None`
    - `async def transfer_trainee(self, source_meeting_id: int, target_meeting_id: int, user_id: int, actor: AuthPrincipal) -> ParticipantEnrollmentDto`
    - `async def revert_transfer(self, source_meeting_id: int, target_meeting_id: int, user_id: int, actor: AuthPrincipal) -> None`
    - `async def mark_excused_absence(self, meeting_id: int, user_id: int, actor: AuthPrincipal) -> None`
    - `async def revoke_excused_absence(self, meeting_id: int, user_id: int, actor: AuthPrincipal) -> None`
    - `async def set_excused_late_arrival(self, meeting_id: int, user_id: int, expected_arrival_at: datetime, actor: AuthPrincipal) -> None`
    - `async def clear_excused_late_arrival(self, meeting_id: int, user_id: int, actor: AuthPrincipal) -> None`
- **Integration Events**:
  - `MeetingCreatedEvent(meeting_id: int, title: str, start_time: datetime, end_time: datetime, participant_ids: tuple[int, ...])`
  - `MeetingScheduleUpdatedEvent(meeting_id: int, title: str, start_time: datetime, end_time: datetime)`
  - `TraineeEnrolledInMeetingEvent(meeting_id: int, user_id: int, source: str)`
  - `TraineeTransferredMeetingEvent(old_meeting_id: int, new_meeting_id: int, user_id: int)`
  - `ParticipantCheckedInEvent(meeting_id: int, user_id: int, checked_in_at: datetime, punctuality_status: str)`
  - `ParticipantUnexcusedAbsenceDetectedEvent(meeting_id: int, user_id: int, occurred_at: datetime)`
  - `ParticipantUnexcusedLateDetectedEvent(meeting_id: int, user_id: int, occurred_at: datetime, late_minutes: int)`
  - `MeetingEvaluationOverdueDetectedEvent(meeting_id: int, user_id: int, role: str, deadline_at: datetime)`

### 2.6. `app/homework/contracts.py` (Bậc 4 — `depends_on: ["user", "team"]`)
- **DTOs**:
  - `HomeworkSummaryDto(id: int, title: str, assignee_deadline: datetime | None)`
  - `UserHomeworkComplianceDto(homework_id: int, user_id: int, deadline: datetime, is_submitted: bool)`
- **Ports (`Protocol`)**:
  - `HomeworkQueryPort`:
    - `async def get_homework_for_user(self, homework_id: int, user_id: int) -> HomeworkSummaryDto | None`
    - `async def list_unsubmitted_for_actor(self, principal: AuthPrincipal, target_user_id: int) -> list[UserHomeworkComplianceDto]`
  - `HomeworkDeadlinePort` *(Thay thế 4 Homework Repositories trong `PostponeStrategy`)*:
    - `async def extend_assignee_deadline(self, homework_id: int, user_id: int, new_deadline: datetime, actor: AuthPrincipal) -> datetime` *(trả về `previous_deadline`)*
    - `async def restore_assignee_deadline(self, homework_id: int, user_id: int, restored_deadline: datetime, actor: AuthPrincipal) -> None`
- **Integration Events**:
  - `HomeworkAssignedEvent(homework_id: int, title: str, assignee_deadlines: dict[int, datetime])`
  - `HomeworkGradedEvent(homework_id: int, user_id: int, score: float, feedback: str | None)`
  - `HomeworkOverdueDetectedEvent(homework_id: int, title: str, user_id: int, deadline_at: datetime)`

### 2.7. `app/duty/contracts.py` (Bậc 5 — `depends_on: ["user", "team", "meeting"]`)
- **DTOs**:
  - `DutyScheduleSummaryDto(id: int, meeting_id: int | None, team_names: tuple[str, ...], responsible_user_ids: tuple[int, ...], status: str, duty_date: datetime)`
- **Ports (`Protocol`)**:
  - `DutyQueryPort`:
    - `async def get_active_duties_by_meeting(self, meeting_id: int) -> list[DutyScheduleSummaryDto]`
    - `async def list_duties_for_actor(self, principal: AuthPrincipal, user_id: int | None = None) -> list[DutyScheduleSummaryDto]`
- **Integration Events**:
  - `DutyScheduledEvent(duty_id: int, meeting_id: int | None, responsible_user_ids: tuple[int, ...], duty_date: datetime)`
  - `DutyEvidenceSubmittedEvent(duty_id: int, submitted_by: int)`
  - `DutyOverdueDetectedEvent(duty_id: int, user_ids: tuple[int, ...], occurred_at: datetime, reason: str)`

### 2.8. `app/permission_request/contracts.py` (Bậc 6 — `depends_on: ["user", "meeting", "homework"]`)
- **DTOs & Enums**:
  - `PermissionStatusLiteral = Literal["SUBMITTED", "APPROVED", "REJECTED", "CANCELLED"]`
  - `PermissionCategoryLiteral = Literal["ABSENCE", "LATE", "POSTPONE", "CHANGE_MEETING", "JOIN_MEETING", "OTHER"]`
  - `PermissionRequestSummaryDto(id: int, user_id: int, category: PermissionCategoryLiteral, status: PermissionStatusLiteral, meeting_id: int | None, old_meeting_id: int | None, homework_id: int | None, start_time: datetime | None, note: str, created_at: datetime)`
- **Ports (`Protocol`)**:
  - `PermissionQueryPort`:
    - `async def get_request_summary(self, request_id: int, principal: AuthPrincipal) -> PermissionRequestSummaryDto | None`
    - `async def list_requests_for_period(self, principal: AuthPrincipal, month: int, year: int, user_id: int | None = None) -> list[PermissionRequestSummaryDto]`
- **Integration Events**:
  - `PermissionRequestSubmittedEvent(request_id: int, user_id: int, category: PermissionCategoryLiteral, note: str)`
  - `PermissionRequestApprovedEvent(request_id: int, user_id: int, category: PermissionCategoryLiteral, meeting_id: int | None, old_meeting_id: int | None, homework_id: int | None, start_time: datetime | None, decided_by: int | None, note: str)`
  - `PermissionRequestRejectedEvent(request_id: int, user_id: int, category: PermissionCategoryLiteral, decided_by: int, decision_note: str)`
  - `PermissionRequestCancelledEvent(request_id: int, user_id: int, category: PermissionCategoryLiteral, cancelled_by: int, cancel_reason: str)`

### 2.9. `app/violation/contracts.py` (Bậc 7 — `depends_on: ["user", "meeting", "homework", "duty", "permission_request"]`)
- **DTOs**:
  - `ViolationEntryTypeLiteral = Literal["CHARGE", "WAIVER"]`
  - `ViolationLedgerEntryDto(id: int, user_id: int, entry_type: ViolationEntryTypeLiteral, weight_delta: int, reference_entry_id: int | None, source_type: str, source_id: str | None, reason: str, occurred_at: datetime)`
  - `UserViolationBalanceDto(user_id: int, active_violation_count: int, total_charges: int, total_waivers: int)`
- **Ports (`Protocol`)**:
  - `ViolationQueryPort`:
    - `async def get_user_balance(self, principal: AuthPrincipal, user_id: int, month: int | None = None, year: int | None = None) -> UserViolationBalanceDto`
    - `async def list_unbilled_active_charges(self, user_id: int, month: int, year: int) -> list[ViolationLedgerEntryDto]`
    - `async def list_entries_for_actor(self, principal: AuthPrincipal, user_id: int, limit: int = 50) -> list[ViolationLedgerEntryDto]`
- **Integration Events**:
  - `ViolationChargedEvent(entry_id: int, user_id: int, source_type: str, reason: str, occurred_at: datetime)`
  - `ViolationWaivedEvent(waiver_entry_id: int, original_entry_id: int, user_id: int, reason: str, occurred_at: datetime)`

### 2.10. `app/bonus_point/contracts.py` (Bậc 7 — `depends_on: ["user", "meeting", "homework", "duty"]`)
- **DTOs**:
  - `BonusEntryTypeLiteral = Literal["AWARD", "REVERSAL"]`
  - `BonusLedgerEntryDto(id: int, user_id: int, entry_type: BonusEntryTypeLiteral, points: int, activity_type: str, reference_entry_id: int | None, reason: str, occurred_at: datetime)`
  - `UserBonusBalanceDto(user_id: int, net_points: int)`
- **Ports (`Protocol`)**:
  - `BonusPointQueryPort`:
    - `async def get_user_net_points(self, principal: AuthPrincipal, user_id: int, month: int | None = None, year: int | None = None) -> UserBonusBalanceDto`
    - `async def list_entries_for_actor(self, principal: AuthPrincipal, user_id: int, month: int | None = None, year: int | None = None) -> list[BonusLedgerEntryDto]`
- **Integration Events**:
  - `BonusPointAwardedEvent(entry_id: int, user_id: int, points: int, activity_type: str, reason: str)`
  - `BonusPointReversedEvent(reversal_entry_id: int, original_entry_id: int, user_id: int, reversed_points: int, reason: str)`

### 2.11. `app/zalo/contracts.py` (Bậc 8 — `depends_on: ["user"]`)
- **DTOs**: `ZaloDeliveryResultDto(user_id: int, delivered: bool, error_message: str | None)`
- **Ports (`Protocol`)**:
  - `ZaloMessagingPort`:
    - `async def send_plain_text_to_user(self, user_id: int, title: str, body: str) -> ZaloDeliveryResultDto`

### 2.12. `app/billing/contracts.py` (Bậc 8 — `depends_on: ["user", "team", "violation"]`)
- **DTOs**: `InvoiceSummaryDto(id: int, user_id: int, fund_code: str, amount: int, status: str, billing_period: date)`
- **Ports (`Protocol`)**:
  - `BillingQueryPort`:
    - `async def list_invoices_for_actor(self, principal: AuthPrincipal, user_id: int | None = None, month: int | None = None, year: int | None = None) -> list[InvoiceSummaryDto]`
- **Integration Events**:
  - `InvoiceCreatedEvent(invoice_id: int, user_id: int, amount: int, reference_code: str, billing_period: date)`
  - `InvoicePaidEvent(invoice_id: int, user_id: int, amount: int, transaction_id: str)`

### 2.13. `app/expense/contracts.py` (Bậc 8 — `depends_on: ["user", "team"]`)
- **DTOs**: `ExpenseSummaryDto(id: int, fund_code: str, amount: int, category: str, spent_at: datetime)`
- **Ports (`Protocol`)**:
  - `ExpenseQueryPort`:
    - `async def get_total_expenses(self, principal: AuthPrincipal, month: int, year: int, fund_code: str | None = None) -> int`

### 2.14. `app/reminder/contracts.py` (Bậc 9 — `depends_on: ["user", "team", "meeting", "homework", "duty", "permission_request", "violation", "bonus_point", "billing", "zalo"]`)
- **DTOs**: `PlainTextNotificationDto(recipient_user_id: int, title: str, content: str, category: str, level: str, action_url: str | None = None)`
- **Ports (`Protocol`)**:
  - `NotificationDispatchPort`:
    - `async def enqueue_user_notification(self, notification: PlainTextNotificationDto) -> None`

### 2.15. `app/report/contracts.py` (Bậc 9 — `depends_on: ["user", "team", "meeting", "homework", "permission_request", "violation", "bonus_point", "billing", "expense"]`)
- **DTOs**:
  - `MemberMonthlySummaryDto(user_id: int, user_name: str, month: int, year: int, net_bonus_points: int, active_violations: int, attended_meetings: int)`
- **Ports (`Protocol`)**:
  - `ReportQueryPort`:
    - `async def get_member_monthly_summary(self, principal: AuthPrincipal, user_id: int, month: int, year: int) -> MemberMonthlySummaryDto`
    - `async def get_monthly_leaderboard(self, principal: AuthPrincipal, month: int, year: int) -> list[MemberMonthlySummaryDto]`

### 2.16. `app/chatbot/contracts.py` (Bậc 10 — `depends_on: ["user", "meeting", "homework", "duty", "permission_request", "violation", "bonus_point", "billing", "report"]`)
- Module đỉnh của DAG (không có module nào phụ thuộc lên `chatbot`); `chatbot/contracts.py` xuất `ChatSessionSummaryDto` làm tài liệu biên giới chuẩn và khóa cứng quy tắc: mọi Tool của Agent chỉ gọi các `*QueryPort` truyền kèm `AuthPrincipal`.

---

## 3. Cấu Hình `backend/tach.toml`

Tệp `backend/tach.toml` lưu chính xác DAG 16 modules trên cùng danh sách `strict_enforced_paths` (khóa cứng ngay từ Pha 1 toàn bộ `app/shared/domain/exceptions.py`, `app/core/principal.py`, và 16 tệp `app/*/contracts.py`; từ Pha 2–6 hoàn tất viết lại module nào sẽ bật `strict = true` cho toàn bộ thư mục module đó).
