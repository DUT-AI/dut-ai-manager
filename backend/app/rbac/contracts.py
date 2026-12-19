"""Public contract for the ``rbac`` module (Tier 2 — depends_on: ["user"])."""

from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class RoleSummaryDto(_FrozenDto):
    id: int
    name: str
    code: str


class ActorAuthorizationDto(_FrozenDto):
    user_id: int
    role_names: tuple[str, ...]
    permissions: frozenset[str]
    is_superuser: bool = False


class ApiKeyPrincipalDto(_FrozenDto):
    key_id: int
    name: str
    role_names: tuple[str, ...]
    permissions: frozenset[str]
    is_superuser: bool = False


class RbacQueryPort(Protocol):
    async def get_user_authorization(self, user_id: int) -> ActorAuthorizationDto: ...

    async def verify_api_key(self, raw_api_key: str) -> ApiKeyPrincipalDto | None: ...


class RbacAssignmentPort(Protocol):
    async def assign_default_role(self, user_id: int) -> None: ...

    async def set_user_roles(self, user_id: int, role_ids: Sequence[int]) -> None: ...
