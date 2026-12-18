"""Team aggregate root — pure Pydantic domain, no framework imports."""

from __future__ import annotations

from collections.abc import Iterable

from pydantic import Field

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.exceptions import ValidationDomainError


class Team(AggregateRoot[int]):
    """Team aggregate owning its membership set."""

    team_name: str
    member_ids: set[int] = Field(default_factory=set)

    @staticmethod
    def _validate_name(name: str) -> str:
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationDomainError("Tên nhóm không được để trống")
        if len(cleaned) > 255:
            raise ValidationDomainError("Tên nhóm tối đa 255 ký tự")
        return cleaned

    @staticmethod
    def _normalize_members(member_ids: Iterable[int] | None) -> set[int]:
        result: set[int] = set()
        for raw in member_ids or ():
            try:
                member_id = int(raw)
            except (TypeError, ValueError) as exc:
                raise ValidationDomainError(
                    "Mã thành viên không hợp lệ", details={"member_id": str(raw)}
                ) from exc
            if member_id <= 0:
                raise ValidationDomainError(
                    "Mã thành viên phải là số dương",
                    details={"member_id": str(raw)},
                )
            result.add(member_id)
        return result

    @classmethod
    def create(
        cls, *, team_name: str, member_ids: Iterable[int] | None = None
    ) -> Team:
        return cls(
            team_name=cls._validate_name(team_name),
            member_ids=cls._normalize_members(member_ids),
        )

    def rename(self, team_name: str) -> None:
        self.team_name = self._validate_name(team_name)

    def replace_members(self, member_ids: Iterable[int] | None) -> None:
        self.member_ids = self._normalize_members(member_ids)

    def add_member(self, user_id: int) -> None:
        self.member_ids = self._normalize_members([*self.member_ids, user_id])

    def remove_member(self, user_id: int) -> None:
        self.member_ids.discard(int(user_id))

    @property
    def member_count(self) -> int:
        return len(self.member_ids)


__all__ = ["Team"]
