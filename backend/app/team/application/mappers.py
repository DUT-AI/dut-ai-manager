"""Mapping helpers for enriching team read models through ``UserQueryPort``."""

from __future__ import annotations

from collections.abc import Iterable

from app.shared.domain.exceptions import ValidationDomainError
from app.team.application.dtos import TeamMemberResponse, TeamResponse
from app.team.domain.entity import Team
from app.user.contracts import UserQueryPort, UserSummaryDto


async def team_to_response(team: Team, user_query: UserQueryPort) -> TeamResponse:
    ordered_ids = sorted(team.member_ids)
    summaries = await user_query.get_summaries_by_ids(ordered_ids)
    members: list[TeamMemberResponse] = []
    for member_id in ordered_ids:
        summary: UserSummaryDto | None = summaries.get(member_id)
        if summary is None:
            continue
        members.append(
            TeamMemberResponse(
                user_id=member_id,
                user_name=summary.name,
                email=summary.email,
                user_avatar_url=summary.avatar_url,
            )
        )
    return TeamResponse(
        id=team.id or 0,
        team_name=team.team_name,
        created_at=team.created_at,
        updated_at=team.updated_at,
        member_count=len(team.member_ids),
        members=members,
    )


async def validate_member_ids(
    member_ids: Iterable[int], user_query: UserQueryPort
) -> None:
    ids = list(dict.fromkeys(int(mid) for mid in member_ids))
    if not ids:
        return
    found = await user_query.get_summaries_by_ids(ids)
    missing = [mid for mid in ids if mid not in found]
    if missing:
        raise ValidationDomainError(
            "Một hoặc nhiều thành viên không tồn tại",
            details={"missing_user_ids": ",".join(str(x) for x in missing)},
        )


__all__ = ["team_to_response", "validate_member_ids"]
