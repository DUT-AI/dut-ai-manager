"""List query handlers must attach joined user summaries to management DTOs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from app.bonus_point.application.queries.list_bonus_points import (
    ListBonusPointsQueryHandler,
)
from app.bonus_point.contracts import BonusLedgerEntryDto
from app.permission_request.application.queries.list_permission_requests import (
    ListPermissionRequestsQueryHandler,
)
from app.permission_request.contracts import PermissionRequestSummaryDto
from app.user.contracts import UserSummaryDto
from app.violation.application.queries.list_violations import (
    ListViolationsQueryHandler,
)
from app.violation.contracts import ViolationLedgerEntryDto
from app.violation.domain.constants import ViolationEntryType

NOW = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)


def _user(user_id: int) -> UserSummaryDto:
    return UserSummaryDto(
        id=user_id,
        name=f"Nguyễn Văn {user_id}",
        email=f"user{user_id}@example.com",
        avatar_url=None,
        timezone="Asia/Ho_Chi_Minh",
        is_active=True,
    )


class _FakeUserQuery:
    def __init__(self, users: dict[int, UserSummaryDto]) -> None:
        self._users = users
        self.requested: list[list[int]] = []

    async def get_summaries_by_ids(self, user_ids: Any) -> dict[int, UserSummaryDto]:
        ids = list(user_ids)
        self.requested.append(ids)
        return {uid: self._users[uid] for uid in ids if uid in self._users}


class _ViolationReadPort:
    def __init__(self, entries: list[ViolationLedgerEntryDto]) -> None:
        self._entries = entries

    async def list_entries(self, **_: Any) -> tuple[list[ViolationLedgerEntryDto], int]:
        return list(self._entries), len(self._entries)


class _BonusReadPort:
    def __init__(self, entries: list[BonusLedgerEntryDto]) -> None:
        self._entries = entries

    async def list_entries(self, **_: Any) -> tuple[list[BonusLedgerEntryDto], int]:
        return list(self._entries), len(self._entries)


class _PermissionReadPort:
    def __init__(self, requests: list[PermissionRequestSummaryDto]) -> None:
        self._requests = requests

    async def list_requests(
        self, **_: Any
    ) -> tuple[list[PermissionRequestSummaryDto], int]:
        return list(self._requests), len(self._requests)


@pytest.mark.asyncio
async def test_violation_list_attaches_joined_user() -> None:
    entries = [
        ViolationLedgerEntryDto(
            id=1,
            user_id=31,
            entry_type=ViolationEntryType.CHARGE.value,
            weight_delta=2,
            reference_entry_id=None,
            source_type="MEETING",
            source_id="5",
            reason="Vắng mặt",
            occurred_at=NOW,
        ),
        ViolationLedgerEntryDto(
            id=2,
            user_id=75,
            entry_type=ViolationEntryType.CHARGE.value,
            weight_delta=1,
            reference_entry_id=None,
            source_type="MEETING",
            source_id="6",
            reason="Đi trễ",
            occurred_at=NOW,
        ),
    ]
    user_query = _FakeUserQuery({31: _user(31)})
    handler = ListViolationsQueryHandler(_ViolationReadPort(entries), user_query=user_query)

    result, total = await handler.execute()

    assert total == 2
    assert result[0].user is not None
    assert result[0].user.name == "Nguyễn Văn 31"
    assert result[0].user.email == "user31@example.com"
    assert result[1].user is None
    assert len(user_query.requested) == 1
    assert set(user_query.requested[0]) == {31, 75}


@pytest.mark.asyncio
async def test_bonus_list_attaches_joined_user() -> None:
    entries = [
        BonusLedgerEntryDto(
            id=10,
            user_id=31,
            entry_type="AWARD",
            points=5,
            activity_type="CLUB_ACTIVITY",
            reference_entry_id=None,
            reason="Tham gia sinh hoạt",
            occurred_at=NOW,
        )
    ]
    handler = ListBonusPointsQueryHandler(
        _BonusReadPort(entries),
        user_query=_FakeUserQuery({31: _user(31)}),
    )

    result, total = await handler.execute()

    assert total == 1
    assert result[0].user is not None
    assert result[0].user.name == "Nguyễn Văn 31"


@pytest.mark.asyncio
async def test_permission_list_attaches_joined_user() -> None:
    requests = [
        PermissionRequestSummaryDto(
            id=20,
            user_id=31,
            category="ABSENCE",
            status="SUBMITTED",
            meeting_id=5,
            old_meeting_id=None,
            homework_id=None,
            start_time=NOW,
            note="Ốm",
            created_at=NOW,
        )
    ]
    handler = ListPermissionRequestsQueryHandler(
        _PermissionReadPort(requests),
        user_query=_FakeUserQuery({31: _user(31)}),
    )

    result, total = await handler.execute()

    assert total == 1
    assert result[0].user is not None
    assert result[0].user.name == "Nguyễn Văn 31"
