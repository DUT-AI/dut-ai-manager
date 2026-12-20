"""GetPermissionRequestDetailQueryHandler — enriched detail projection."""

from __future__ import annotations

from app.homework.contracts import HomeworkQueryPort, HomeworkSummaryDto
from app.meeting.contracts import MeetingQueryPort, MeetingSummaryDto
from app.permission_request.application.ports import PermissionRequestReadPort
from app.permission_request.schemas import PermissionRequestDetailDto
from app.shared.domain.exceptions import EntityNotFoundError
from app.user.contracts import UserQueryPort, UserSummaryDto


class GetPermissionRequestDetailQueryHandler:
    """Read one permission request detail enriched with user and target context."""

    def __init__(
        self,
        read_port: PermissionRequestReadPort,
        user_query: UserQueryPort | None = None,
        meeting_query: MeetingQueryPort | None = None,
        homework_query: HomeworkQueryPort | None = None,
    ) -> None:
        self._read_port = read_port
        self._user_query = user_query
        self._meeting_query = meeting_query
        self._homework_query = homework_query

    async def execute(self, request_id: int) -> PermissionRequestDetailDto:
        detail = await self._read_port.get_request_detail(request_id)
        if detail is None:
            raise EntityNotFoundError(
                "Không tìm thấy đơn xin phép",
                details={"request_id": request_id},
            )

        users_by_id: dict[int, UserSummaryDto] = {}
        if self._user_query is not None:
            user_ids = list(
                dict.fromkeys(
                    uid
                    for uid in (
                        detail.user_id,
                        detail.decided_by,
                        detail.cancelled_by,
                    )
                    if uid is not None
                )
            )
            if user_ids:
                users_by_id = await self._user_query.get_summaries_by_ids(
                    user_ids
                )

        homework: HomeworkSummaryDto | None = None
        if detail.homework_id is not None and self._homework_query is not None:
            homework = await self._homework_query.get_homework_summary(
                detail.homework_id, detail.user_id
            )

        meeting: MeetingSummaryDto | None = None
        if detail.meeting_id is not None and self._meeting_query is not None:
            meeting = await self._meeting_query.get_meeting_summary(
                detail.meeting_id
            )

        old_meeting: MeetingSummaryDto | None = None
        if (
            detail.old_meeting_id is not None
            and self._meeting_query is not None
        ):
            old_meeting = await self._meeting_query.get_meeting_summary(
                detail.old_meeting_id
            )

        return detail.model_copy(
            update={
                "user": users_by_id.get(detail.user_id),
                "decided_by_user": (
                    users_by_id.get(detail.decided_by)
                    if detail.decided_by is not None
                    else None
                ),
                "cancelled_by_user": (
                    users_by_id.get(detail.cancelled_by)
                    if detail.cancelled_by is not None
                    else None
                ),
                "homework": homework,
                "meeting": meeting,
                "old_meeting": old_meeting,
            }
        )


__all__ = ["GetPermissionRequestDetailQueryHandler"]
