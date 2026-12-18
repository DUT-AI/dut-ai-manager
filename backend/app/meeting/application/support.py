"""Application-layer helpers shared by meeting handlers."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from app.shared.domain.datetime_types import parse_datetime_to_utc
from app.shared.domain.exceptions import ValidationDomainError
from app.user.contracts import UserQueryPort, UserSummaryDto


def parse_client_time_to_utc(client_time: str) -> datetime:
    """Parse an ISO client timestamp into UTC or raise ``ValidationDomainError``."""
    try:
        parsed = parse_datetime_to_utc(client_time)
    except Exception as err:  # noqa: BLE001 - normalize parser failures
        raise ValidationDomainError(
            "Invalid occurred_at", details={"occurred_at": client_time}
        ) from err
    if parsed is None:
        raise ValidationDomainError(
            "Invalid occurred_at", details={"occurred_at": client_time}
        )
    return parsed


async def load_users(
    user_query: UserQueryPort, user_ids: Iterable[int]
) -> dict[int, UserSummaryDto]:
    ids = [int(uid) for uid in user_ids if uid is not None]
    if not ids:
        return {}
    return await user_query.get_summaries_by_ids(ids)


__all__ = ["load_users", "parse_client_time_to_utc"]
