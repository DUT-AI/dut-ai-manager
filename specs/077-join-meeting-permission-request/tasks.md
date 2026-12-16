---

description: "Danh sách tác vụ triển khai cho tính năng Đơn xin phép tham gia buổi sinh hoạt (JOIN_MEETING)"
---

# Tasks: Đơn Xin Phép Tham Gia Buổi Sinh Hoạt (`JOIN_MEETING`)

**Input**: Design documents from `/specs/077-join-meeting-permission-request/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/api-contract.md`, `quickstart.md`

**Tests**: Có bao gồm unit tests bắt buộc theo Hiến pháp dự án (Development Workflow & Quality Gates #1 — mọi thay đổi domain entity/use case/tính toán sức chứa phải có `pytest`).

**Organization**: Tác vụ được nhóm theo từng User Story trong `spec.md` để có thể triển khai và kiểm thử độc lập từng phần.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác file, không phụ thuộc tác vụ chưa xong)
- **[Story]**: Nhãn User Story tương ứng (`[US1]`, `[US2]`, `[US3]`)
- Mọi tác vụ đều nêu rõ đường dẫn tệp cụ thể.

---

## Phase 1: Setup (Kiểm tra nền tảng hiện tại)

**Purpose**: Xác nhận bộ test hiện tại đang pass trước khi chỉnh sửa (đảm bảo Zero Regression).

- [X] T001 Chạy baseline test cho các tính năng permission và meeting hiện có bằng `pytest backend/tests/unit/meeting/test_change_meeting_permission_request.py backend/tests/unit/auth/test_permission_strategies.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Xây dựng các khối Domain Value Object, Payload, Entity và Event nền tảng cho `JOIN_MEETING` (bắt buộc hoàn thành trước mọi User Story).

**⚠️ CRITICAL**: Không bắt đầu triển khai các User Story trước khi hoàn thành Phase 2.

- [X] T002 Thêm giá trị `JOIN_MEETING = "JOIN_MEETING"` vào `RequestCategory(StrEnum)` trong `backend/app/permission_request/domain/value_objects.py`
- [X] T003 Thêm `JoinMeetingPayload(BasePermissionPayload)` bất biến (`category: Literal[RequestCategory.JOIN_MEETING] = RequestCategory.JOIN_MEETING`, `meeting_id: int` bắt buộc) và cập nhật `PermissionPayloadUnion` trong `backend/app/permission_request/domain/payloads.py`
- [X] T004 [P] Cập nhật property `meeting_id` của `PermissionRequest` bổ sung nhánh `JoinMeetingPayload(meeting_id=mid)` trong `backend/app/permission_request/domain/entity.py`
- [X] T005 [P] Thêm Domain Event `MeetingParticipantJoined(DomainEvent)` (`request_id: int`, `user_id: int`, `meeting_id: int`, `note: str = ""`) trong `backend/app/permission_request/domain/events.py`

**Checkpoint**: Khối Domain cho `JOIN_MEETING` hoàn chỉnh — có thể triển khai các User Story.

---

## Phase 3: User Story 1 - Thành viên gửi đơn xin tham gia buổi sinh hoạt chưa có tên mình và được tự động duyệt (Priority: P1) 🎯 MVP

**Goal**: Thành viên chưa có tên trong buổi sinh hoạt sắp diễn ra có thể gửi đơn `JOIN_MEETING`, được xác thực hợp lệ (chưa tham gia, buổi chưa bắt đầu), tự động phê duyệt ngay và ghi danh vào danh sách tham gia mà không ảnh hưởng các buổi khác; đồng thời hỗ trợ hoàn tác khi xóa đơn.

**Independent Test**: Gửi đơn `JOIN_MEETING` qua `CreatePermissionRequestUseCase` (hoặc `POST /api/v1/permissions`) cho buổi sinh hoạt tương lai chưa có tên user -> đơn được lưu, user được thêm vào `meeting_participants` với `role=TRAINEE`, `attendance_status=NOT_CHECKED_IN`; gửi trùng khi đã có tên hoặc khi buổi đã bắt đầu -> trả lỗi `400`.

### Implementation for User Story 1

- [X] T006 [US1] Tạo `JoinMeetingStrategy(PermissionStrategy[JoinMeetingPayload])` triển khai `validate` (kiểm tra `meeting_id` bắt buộc, buổi tồn tại `404`, `now < ensure_utc(meeting.start_time)`, user chưa có mặt trong `meeting.participants`), `on_created` (gọi `participant_repo.add_participant` với `role=ParticipantRole.TRAINEE`, `attendance_status=AttendanceStatus.NOT_CHECKED_IN`, `punctuality_status=PunctualityStatus.PENDING`, không gỡ buổi khác, phát `MeetingParticipantJoined`) và `on_deleted` (chỉ hoàn tác khi buổi chưa bắt đầu và user chưa điểm danh rồi gọi `participant_repo.remove_participant`) trong `backend/app/permission_request/application/strategies/join_meeting_strategy.py`
- [X] T007 [P] [US1] Export `JoinMeetingStrategy` trong `backend/app/permission_request/application/strategies/__init__.py`
- [X] T008 [P] [US1] Bổ sung `PermissionStrategy[JoinMeetingPayload]` vào type alias `StrategyInstance` trong `backend/app/permission_request/application/strategies/registry.py`
- [X] T009 [US1] Thêm helper `_build_join_meeting(meeting_id: int | None) -> JoinMeetingPayload` (báo lỗi `400` *"Vui lòng chọn buổi sinh hoạt muốn tham gia"* nếu thiếu `meeting_id`) và nhánh `case RequestCategory.JOIN_MEETING:` trong `CreatePermissionRequestUseCase._build_payload` tại `backend/app/permission_request/application/create_permission_request_use_case.py`
- [X] T010 [US1] Đăng ký `JoinMeetingStrategy(repo, meeting_repo, participant_repo)` vào `PermissionRequestModuleProvider.get_strategy_registry` trong `backend/app/permission_request/providers.py`

### Tests for User Story 1

- [X] T011 [US1] Viết unit tests cho US1 (happy path auto-approve, user đã có mặt -> `400`, buổi đã bắt đầu/kết thúc -> `400`, buổi không tồn tại -> `404`, giữ nguyên buổi khác, hoàn tác `on_deleted` và chặn hoàn tác khi đã điểm danh/đã bắt đầu, khôi phục đơn) trong `backend/tests/unit/meeting/test_join_meeting_permission_request.py`

**Checkpoint**: User Story 1 hoạt động đầy đủ và kiểm thử độc lập bằng `pytest` thành công (MVP Backend).

---

## Phase 4: User Story 2 - Kiểm soát sức chứa chỗ ngồi và ngăn chặn vượt quá giới hạn phòng (Priority: P1)

**Goal**: Áp dụng khóa giao dịch (`SELECT ... FOR UPDATE`) và kiểm tra ghế trống SSOT theo công thức `MAX_SEATS - (active_participants - absence_participants) > 0` khi tạo/khôi phục đơn `JOIN_MEETING`, đồng thời bổ sung `is_participating` trên API buổi sinh hoạt sắp tới để Frontend lọc chính xác các buổi user chưa tham gia kèm số ghế trống.

**Independent Test**: Tạo đơn `JOIN_MEETING` vào buổi hết chỗ (`available_seats == 0`) -> trả `400`; thêm 1 đơn `ABSENCE` cho participant hiện hữu -> gửi lại đơn `JOIN_MEETING` thành công; gọi `GET /api/v1/meetings/upcoming-with-seats` trả về `is_participating: true` cho buổi user đang tham gia và `false` cho buổi chưa tham gia.

### Implementation for User Story 2

- [X] T012 [US2] Cập nhật `JoinMeetingStrategy.validate` sử dụng `self.meeting_repo.get_meeting_with_lock(meeting_id)` và tính `available_seats = meeting.calculate_available_seats(max_seats=settings.MAX_SEATS, absence_user_ids=self.permission_repo.get_absence_user_ids_by_meeting(meeting_id))`, raise `400` (*"Buổi sinh hoạt đã hết chỗ ngồi (0/{settings.MAX_SEATS})"*) khi `available_seats <= 0` trong `backend/app/permission_request/application/strategies/join_meeting_strategy.py`
- [X] T013 [P] [US2] Thêm trường non-null `is_participating: bool = False` vào `MeetingSeatAvailabilityDto` trong `backend/app/meeting/schemas/meeting_schemas.py`
- [X] T014 [US2] Cập nhật `GetUpcomingMeetingsWithSeatsUseCase.execute` nhận thêm tham số `user_id: int | None = None` và tính `is_participating = any(p.user_id == user_id for p in m.participants)` cho từng `MeetingSeatAvailabilityDto` trong `backend/app/meeting/application/get_upcoming_meetings_with_seats_use_case.py`
- [X] T015 [US2] Cập nhật endpoint `GET /upcoming-with-seats` truyền `user_id=current_user.id` vào `GetUpcomingMeetingsWithSeatsUseCase.execute(...)` trong `backend/app/meeting/controllers/meeting_controller.py`

### Tests for User Story 2

- [X] T016 [US2] Bổ sung unit tests cho US2 (chặn khi `available_seats == 0`, thành công khi có đơn `ABSENCE` nhả ghế, xác minh gọi `get_meeting_with_lock`, và kiểm thử `GetUpcomingMeetingsWithSeatsUseCase` trả đúng `is_participating` theo `user_id`) trong `backend/tests/unit/meeting/test_join_meeting_permission_request.py`

**Checkpoint**: User Story 1 và User Story 2 hoàn chỉnh phía Backend, đảm bảo 100% an toàn sức chứa và hợp đồng API.

---

## Phase 5: User Story 3 - Quản lý, hiển thị trực quan trên Web và gửi thông báo đa kênh (Priority: P2)

**Goal**: Gửi thông báo văn bản thuần (plain text) khi thành viên xin tham gia buổi sinh hoạt thành công (cho cả thành viên và phòng quản lý), đồng bộ OpenAPI types sang Web Frontend, và hiển thị đầy đủ luồng tạo đơn, lọc danh sách, xem chi tiết và thùng rác cho `JOIN_MEETING` trên Web.

**Independent Test**: Tạo đơn `JOIN_MEETING` từ Web Frontend -> dropdown chỉ hiện các buổi sắp diễn ra chưa tham gia kèm thẻ số ghế còn lại, buổi đầy bị disable; sau khi gửi, thông báo plain text được phát đi, bảng đơn lọc theo `JOIN_MEETING` hiển thị nhãn `Xin tham gia buổi sinh hoạt` (màu `cyan`) và Drawer chi tiết hiển thị đầy đủ buổi sinh hoạt đích.

### Backend Notifications for User Story 3

- [X] T017 [US3] Cập nhật `PermissionRequestNotificationHandler` (thêm `case RequestCategory.JOIN_MEETING: category_text = "Xin tham gia buổi sinh hoạt"`) và triển khai `MeetingParticipantJoinedNotificationHandler(EventHandler[MeetingParticipantJoined])` gửi thông báo văn bản thuần cho thành viên (kèm cảnh báo lịch trực nhật phòng Lab nếu buổi có `active_duties`) và phòng quản lý Discord/Zalo trong `backend/app/permission_request/application/event_handlers.py`
- [X] T018 [P] [US3] Đăng ký provider `get_meeting_participant_joined_notification_handler` trong `PermissionRequestModuleProvider` tại `backend/app/permission_request/providers.py`
- [X] T019 [P] [US3] Đăng ký `EventBus.register(MeetingParticipantJoined, MeetingParticipantJoinedNotificationHandler)` trong `backend/app/core/events.py`
- [X] T020 [US3] Bổ sung unit tests cho `MeetingParticipantJoinedNotificationHandler` và `PermissionRequestNotificationHandler` (xác minh gửi thông báo cá nhân + room và không chứa ký tự markdown thô) trong `backend/tests/unit/meeting/test_join_meeting_permission_request.py`

### Web Frontend for User Story 3

- [X] T021 [US3] Sinh lại kiểu TypeScript tự động từ OpenAPI (`npm run generate:api`) cập nhật `RequestCategory` (`"JOIN_MEETING"`) và `MeetingSeatAvailabilityDto` (`is_participating: boolean`) trong `frontend/src/types/api.generated.d.ts`
- [X] T022 [P] [US3] Thêm cấu hình màu `join_meeting: 'cyan'` vào `CATEGORY_COLORS` và nhãn `join_meeting: 'Xin tham gia buổi sinh hoạt'` vào `CATEGORY_LABELS` trong `frontend/src/features/rbac/components/permissions/constants.ts`
- [X] T023 [P] [US3] Cập nhật `PermissionFormModal` thêm `<Option value="JOIN_MEETING">Xin tham gia buổi sinh hoạt</Option>`, hiển thị Select buổi sinh hoạt lọc `!m.is_participating` kèm thẻ số ghế còn lại và `disabled={m.is_full}`, ẩn `start_time` và `old_meeting_id` khi `category === 'JOIN_MEETING'` trong `frontend/src/features/rbac/components/permissions/PermissionFormModal.tsx`
- [X] T024 [P] [US3] Cập nhật `PermissionRequestModal` (modal tạo đơn phía người dùng) thêm tùy chọn `JOIN_MEETING`, lọc `!m.is_participating` kèm thẻ số ghế còn lại và `disabled={m.is_full}`, ẩn `start_time` và `old_meeting_id` trong `frontend/src/features/users/components/PermissionRequestModal.tsx`
- [X] T025 [P] [US3] Cập nhật `PermissionFilterBar` thêm `<Option value="JOIN_MEETING">Xin tham gia buổi sinh hoạt</Option>` ở cả bộ lọc desktop và mobile trong `frontend/src/features/rbac/components/permissions/PermissionFilterBar.tsx`
- [X] T026 [P] [US3] Cập nhật `PermissionDetailDrawer` hiển thị rõ thời gian buổi sinh hoạt (`DD/MM/YYYY HH:mm`) và tiêu đề phù hợp cho đơn `JOIN_MEETING` trong `frontend/src/features/rbac/components/permissions/PermissionDetailDrawer.tsx`
- [X] T027 [P] [US3] Cập nhật `TrashPermissionRequestPage` hiển thị thông tin buổi sinh hoạt khi `rec.category === 'JOIN_MEETING'` trong `frontend/src/features/trash/pages/TrashPermissionRequestPage.tsx`

**Checkpoint**: Tất cả 3 User Story đã hoàn thiện từ Backend đến Web Frontend và hoạt động độc lập, đồng bộ.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Kiểm tra chất lượng toàn diện, lint, build production và xác thực theo `quickstart.md`.

- [X] T028 Chạy kiểm thử tự động Backend (`pytest backend/tests/unit/meeting/ backend/tests/unit/auth/test_permission_strategies.py -v`) và kiểm tra lint/DTZ (`ruff check backend/app/permission_request backend/app/meeting backend/app/core/events.py`)
- [X] T029 [P] Chạy kiểm tra biên dịch TypeScript (`npx tsc -b`) và build production (`npm run build`) tại `frontend/`
- [X] T030 Xác thực lại toàn bộ kịch bản end-to-end theo danh sách kiểm tra trong `specs/077-join-meeting-permission-request/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Chạy ngay lập tức.
- **Foundational (Phase 2)**: Phụ thuộc Phase 1 — **CHẶN** toàn bộ User Stories.
- **User Story 1 (Phase 3 - P1)**: Phụ thuộc Phase 2.
- **User Story 2 (Phase 4 - P1)**: Phụ thuộc Phase 3 (mở rộng `JoinMeetingStrategy.validate` từ T006; các task `meeting/` T013–T015 có thể chạy song song với T012).
- **User Story 3 (Phase 5 - P2)**:
  - Nhóm Backend Notifications (T017–T020) phụ thuộc Phase 2 (đã có `MeetingParticipantJoined`).
  - Nhóm Web Frontend (T021–T027) phụ thuộc T013–T015 và T021 (`npm run generate:api`). Sau khi T021 xong, toàn bộ T022–T027 chạy song song được.
- **Polish (Phase 6)**: Phụ thuộc hoàn tất Phase 3, 4, 5.

### Parallel Opportunities

- **Phase 2**: T004 và T005 chạy song song ngay sau T003.
- **Phase 3 (US1)**: T007 và T008 chạy song song sau T006.
- **Phase 4 (US2)**: T012 và T013 chạy song song.
- **Phase 5 (US3)**:
  - Backend: T018 và T019 chạy song song sau T017.
  - Frontend: Sau khi chạy T021 (`npm run generate:api`), tất cả 6 file UI (T022, T023, T024, T025, T026, T027) đều độc lập và chạy song song được.
- **Phase 6**: T028 (Backend pytest + ruff) và T029 (Frontend tsc + build) chạy song song.

---

## Parallel Example: User Story 3 (Web Frontend)

```bash
# Sau khi hoàn tất T021 (npm run generate:api), có thể triển khai song song toàn bộ 6 tệp UI:
Task T022: "Cập nhật CATEGORY_COLORS và CATEGORY_LABELS trong frontend/src/features/rbac/components/permissions/constants.ts"
Task T023: "Cập nhật PermissionFormModal.tsx"
Task T024: "Cập nhật PermissionRequestModal.tsx"
Task T025: "Cập nhật PermissionFilterBar.tsx"
Task T026: "Cập nhật PermissionDetailDrawer.tsx"
Task T027: "Cập nhật TrashPermissionRequestPage.tsx"
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2 — Backend Core)

1. Hoàn thành Phase 1 (Setup) + Phase 2 (Foundational).
2. Hoàn thành Phase 3 (US1) và Phase 4 (US2) để có lõi Backend an toàn sức chứa + API hoàn chỉnh.
3. Chạy `pytest` xác minh toàn bộ quy tắc nghiệp vụ cốt lõi.

### Incremental Delivery (Full Feature)

4. Hoàn thành Phase 5 (US3): Backend Notifications + `npm run generate:api` + 6 component Web Frontend.
5. Hoàn thành Phase 6 (Polish): `pytest`, `ruff check`, `npx tsc -b`, `npm run build` và đối chiếu `quickstart.md`.
