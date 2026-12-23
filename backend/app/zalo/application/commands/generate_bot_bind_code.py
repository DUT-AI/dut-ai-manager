"""GenerateBotBindCodeCommandHandler — create a 6-character bot bind code."""

from __future__ import annotations

import secrets
import string

from app.core.principal import AuthPrincipal
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserZaloLinkPort
from app.zalo.schemas import ZaloBindCodeResponse


class GenerateBotBindCodeCommandHandler:
    def __init__(
        self, zalo_link_port: UserZaloLinkPort, uow: AsyncUnitOfWork
    ) -> None:
        self._zalo_link_port = zalo_link_port
        self._uow = uow

    async def execute(self, actor: AuthPrincipal) -> ZaloBindCodeResponse:
        user_id = actor.user_id
        alphabet = string.ascii_uppercase + string.digits
        bind_code = "".join(secrets.choice(alphabet) for _ in range(6))
        await self._zalo_link_port.set_zalo_bind_code(user_id, bind_code)
        async with self._uow:
            await self._uow.commit()
        return ZaloBindCodeResponse(bind_code=bind_code)


__all__ = ["GenerateBotBindCodeCommandHandler"]
