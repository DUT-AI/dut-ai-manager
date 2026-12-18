"""SubmitDutyEvidenceCommandHandler — uploads evidence and submits via aggregate."""

from __future__ import annotations

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from app.core.principal import AuthPrincipal
from app.duty.application.dtos import (
    DutyResponse,
    SubmitDutyEvidenceCommand,
)
from app.duty.application.mappers import enrich_duty
from app.duty.application.ports import (
    DutyRepositoryPort,
    EvidenceStoragePort,
)
from app.duty.domain.entity import DutyStatus
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    ValidationDomainError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class SubmitDutyEvidenceCommandHandler:
    def __init__(
        self,
        duty_repo: DutyRepositoryPort,
        storage: EvidenceStoragePort,
        uow: AsyncUnitOfWork,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> None:
        self._duty_repo = duty_repo
        self._storage = storage
        self._uow = uow
        self._team_query = team_query
        self._user_query = user_query
        self._meeting_query = meeting_query

    @staticmethod
    def _is_admin(actor: AuthPrincipal) -> bool:
        roles = {role.lower() for role in actor.role_names}
        return (
            bool(roles & {"admin", "superadmin", "hr"})
            or actor.has_permission("duty:update")
            or actor.has_permission("duty:create")
        )

    async def _authorize(
        self, duty, actor_id: int, *, is_admin: bool
    ) -> None:
        if is_admin:
            return
        for team_id in duty.team_ids:
            team = await self._team_query.get_team(team_id)
            if team is not None and actor_id in team.member_ids:
                return
        if duty.meeting_id is not None:
            enrollment = await self._meeting_query.get_participant_enrollment(
                duty.meeting_id, actor_id
            )
            if enrollment is not None:
                return
        raise ForbiddenError(
            "Bạn không thuộc nhóm trực nhật hoặc buổi sinh hoạt phụ trách ca này"
        )

    async def execute(
        self,
        duty_id: int,
        command: SubmitDutyEvidenceCommand,
        actor: AuthPrincipal,
    ) -> DutyResponse:
        actor_id = actor.user_id
        is_admin = self._is_admin(actor) or command.is_admin
        now = datetime.now(UTC)
        async with self._uow:
            duty = await self._duty_repo.get_by_id(duty_id)
            if duty is None:
                raise EntityNotFoundError(
                    "Ca trực nhật không tồn tại", details={"duty_id": duty_id}
                )
            deadline_dt = (
                datetime.combine(
                    duty.duty_date,
                    time(22, 0, 0),
                    tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"),
                )
                .astimezone(UTC)
            )
            if (
                not is_admin
                and now > deadline_dt
                and duty.status != DutyStatus.COMPLETED
            ):
                raise ValidationDomainError(
                    "Đã quá hạn nộp minh chứng trực nhật "
                    f"(Hạn chót: 22:00 ngày {duty.duty_date.strftime('%d/%m/%Y')})"
                )
            await self._authorize(duty, actor_id, is_admin=is_admin)
            existing_urls = list(duty.evidence_image_urls)
            if not command.evidence and not existing_urls:
                raise ValidationDomainError(
                    "Vui lòng tải lên ít nhất 1 ảnh minh chứng thành phẩm"
                )
            target_checklist = (
                command.checklist
                if command.checklist is not None
                else duty.checklist
            )
            if not any(
                item.checked or item.completed for item in target_checklist
            ):
                raise ValidationDomainError(
                    "Vui lòng tích chọn ít nhất 1 đầu việc trực nhật đã thực hiện"
                )
            uploaded_urls: list[str] = []
            for item in command.evidence:
                ext = (
                    item.filename.split(".")[-1]
                    if "." in item.filename
                    else "jpg"
                )
                ts = now.strftime("%Y%m%d_%H%M%S_%f")
                url = await self._storage.upload_file(
                    data=item.content,
                    object_name=f"duties/{duty_id}/{ts}.{ext}",
                    content_type=item.content_type or "image/jpeg",
                )
                uploaded_urls.append(url)
            merged_note = self._merge_note(duty.note, command.note)
            duty.submit_evidence(
                submitted_by=actor_id,
                evidence_urls=[*existing_urls, *uploaded_urls],
                checklist=target_checklist,
                note=merged_note,
                submitted_at=now,
            )
            saved = await self._duty_repo.update(duty)
            self._uow.track(duty, aggregate_type="duty")
            await self._uow.commit()
        return await enrich_duty(
            saved,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )

    @staticmethod
    def _merge_note(
        existing_note: str | None, new_note: str | None
    ) -> str | None:
        if not new_note or not new_note.strip():
            return existing_note
        trimmed = new_note.strip()
        if existing_note:
            return (
                existing_note
                if trimmed in existing_note
                else f"{existing_note}\n{trimmed}"
            )
        return trimmed


__all__ = ["SubmitDutyEvidenceCommandHandler"]
