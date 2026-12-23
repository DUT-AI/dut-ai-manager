"""Mapping and validation helpers for the ``duty`` application layer."""

from __future__ import annotations

from collections.abc import Sequence

from app.duty.application.dtos import DutyResponse
from app.duty.domain.entity import CleaningDuty
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.exceptions import ValidationDomainError
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


async def validate_team_ids(
    team_ids: Sequence[int], team_query: TeamQueryPort
) -> None:
    ids = list(dict.fromkeys(team_ids))
    if not ids:
        return
    found = await team_query.get_teams_by_ids(ids)
    missing = [team_id for team_id in ids if team_id not in found]
    if missing:
        raise ValidationDomainError(
            "Một hoặc nhiều nhóm không tồn tại",
            details={
                "missing_team_ids": ",".join(str(team_id) for team_id in missing)
            },
        )


async def validate_responsible_ids(
    user_ids: Sequence[int], user_query: UserQueryPort
) -> None:
    ids = list(dict.fromkeys(user_ids))
    if not ids:
        return
    found = await user_query.get_summaries_by_ids(ids)
    missing = [user_id for user_id in ids if user_id not in found]
    inactive = [
        user_id
        for user_id in ids
        if user_id in found and not found[user_id].is_active
    ]
    if missing or inactive:
        raise ValidationDomainError(
            "Một hoặc nhiều người phụ trách không tồn tại hoặc đã ngưng hoạt động",
            details={
                "missing_user_ids": ",".join(str(uid) for uid in missing),
                "inactive_user_ids": ",".join(str(uid) for uid in inactive),
            },
        )


async def enrich_duties(
    duties: Sequence[CleaningDuty],
    *,
    team_query: TeamQueryPort,
    user_query: UserQueryPort,
    meeting_query: MeetingQueryPort,
) -> list[DutyResponse]:
    if not duties:
        return []

    team_ids: set[int] = set()
    user_ids: set[int] = set()
    meeting_ids: set[int] = set()
    for duty in duties:
        team_ids.update(duty.team_ids)
        if duty.responsible_ids:
            user_ids.update(duty.responsible_ids)
        if duty.submitted_by is not None:
            user_ids.add(duty.submitted_by)
        if duty.meeting_id is not None:
            meeting_ids.add(duty.meeting_id)

    team_map = (
        await team_query.get_teams_by_ids(sorted(team_ids)) if team_ids else {}
    )
    user_map = (
        await user_query.get_summaries_by_ids(sorted(user_ids)) if user_ids else {}
    )
    meeting_titles: dict[int, str] = {}
    for meeting_id in sorted(meeting_ids):
        summary = await meeting_query.get_meeting_summary(meeting_id)
        if summary is not None:
            meeting_titles[meeting_id] = summary.title

    responses: list[DutyResponse] = []
    for duty in duties:
        team_names = [
            team_map[team_id].team_name
            if team_id in team_map
            else f"Team {team_id}"
            for team_id in duty.team_ids
        ]
        meeting_title = (
            meeting_titles.get(duty.meeting_id)
            if duty.meeting_id is not None
            else None
        )
        submitter = (
            user_map.get(duty.submitted_by)
            if duty.submitted_by is not None
            else None
        )
        submitter_name = submitter.name if submitter is not None else None
        responses.append(
            DutyResponse(
                id=duty.id or 0,
                duty_date=duty.duty_date,
                start_time=duty.start_time,
                end_time=duty.end_time,
                team_ids=list(duty.team_ids),
                team_name=", ".join(team_names) if team_names else None,
                team_names=team_names,
                meeting_id=duty.meeting_id,
                meeting_title=meeting_title,
                status=duty.status.value,
                responsible_ids=list(duty.responsible_ids),
                random_round=duty.random_round,
                checklist=list(duty.checklist),
                note=duty.note,
                evidence_image_urls=list(duty.evidence_image_urls),
                submitted_by=duty.submitted_by,
                submitter_name=submitter_name,
                submitted_by_name=submitter_name,
                submitted_at=duty.submitted_at,
                rejection_reason=duty.rejection_reason,
                approved_by=duty.approved_by,
                approved_at=duty.approved_at,
                rejected_by=duty.rejected_by,
                rejected_at=duty.rejected_at,
                created_at=duty.created_at,
                updated_at=duty.updated_at,
            )
        )
    return responses


async def enrich_duty(
    duty: CleaningDuty,
    *,
    team_query: TeamQueryPort,
    user_query: UserQueryPort,
    meeting_query: MeetingQueryPort,
) -> DutyResponse:
    responses = await enrich_duties(
        [duty],
        team_query=team_query,
        user_query=user_query,
        meeting_query=meeting_query,
    )
    return responses[0]


__all__ = [
    "enrich_duties",
    "enrich_duty",
    "validate_responsible_ids",
    "validate_team_ids",
]
