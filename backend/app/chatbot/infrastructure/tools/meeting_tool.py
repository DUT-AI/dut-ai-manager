"""Principal-scoped meeting lookup tool using ``MeetingQueryPort``."""

from __future__ import annotations

from datetime import UTC, datetime

from app.chatbot.infrastructure.tools.base import BaseChatbotTool
from app.core.principal import AuthPrincipal
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.datetime_types import parse_datetime_to_utc
from app.shared.domain.exceptions import ValidationDomainError


class MeetingTool(BaseChatbotTool):
    name = "get_my_upcoming_meetings"
    description = (
        "Tra cứu các buổi họp sắp tới mà người dùng hiện tại có quyền tham gia."
    )
    parameters = {
        "type": "object",
        "properties": {
            "from_time": {
                "type": "string",
                "description": "Thời điểm bắt đầu tra cứu (ISO datetime, mặc định hiện tại).",
            }
        },
        "required": [],
    }
    required_permissions = []

    def __init__(self, meeting_query: MeetingQueryPort) -> None:
        self._meeting_query = meeting_query

    async def execute(
        self, args: dict[str, object], principal: AuthPrincipal
    ) -> dict[str, object]:
        raw_from_time = args.get("from_time")
        from_time = datetime.now(UTC)
        if isinstance(raw_from_time, str) and raw_from_time.strip():
            try:
                parsed = parse_datetime_to_utc(raw_from_time)
            except ValueError as exc:
                raise ValidationDomainError(
                    "from_time không hợp lệ", details={"from_time": raw_from_time}
                ) from exc
            if parsed is None:
                raise ValidationDomainError("from_time không hợp lệ")
            from_time = parsed
        meetings = await self._meeting_query.list_upcoming_for_actor(
            principal, from_time
        )
        return {
            "total_meetings": len(meetings),
            "meetings": [
                {
                    "id": meeting.id,
                    "title": meeting.title,
                    "start_time": meeting.start_time.isoformat(),
                    "end_time": meeting.end_time.isoformat(),
                    "max_seats": meeting.max_seats,
                    "available_seats": meeting.available_seats,
                    "require_check_in": meeting.require_check_in,
                }
                for meeting in meetings
            ],
        }


__all__ = ["MeetingTool"]
