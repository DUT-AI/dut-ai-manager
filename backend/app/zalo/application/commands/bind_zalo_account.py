"""BindZaloAccountCommandHandler — link a user's Zalo account via OAuth."""

from __future__ import annotations

from loguru import logger

from app.core.principal import AuthPrincipal
from app.shared.domain.exceptions import DomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserZaloLinkPort
from app.zalo.infrastructure.zalo_client import ZaloClient
from app.zalo.schemas import ZaloBindRequest, ZaloProfileDto


class BindZaloAccountCommandHandler:
    def __init__(
        self,
        zalo_client: ZaloClient,
        zalo_link_port: UserZaloLinkPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._zalo_client = zalo_client
        self._zalo_link_port = zalo_link_port
        self._uow = uow

    async def execute(
        self, data: ZaloBindRequest, actor: AuthPrincipal
    ) -> ZaloProfileDto:
        user_id = actor.user_id
        try:
            access_token = await self._zalo_client.get_access_token(
                data.oauth_code, data.code_verifier
            )
            profile = await self._zalo_client.get_user_profile(access_token)
            await self._zalo_link_port.bind_zalo_id(user_id, profile.id)
            async with self._uow:
                await self._uow.commit()
        except DomainError:
            raise
        except Exception as exc:
            logger.error(f"Lỗi khi liên kết Zalo: {exc}")
            raise DomainError(
                "Lỗi khi liên kết Zalo", details={"user_id": user_id}
            ) from exc
        return ZaloProfileDto(id=profile.id, name=profile.name)


__all__ = ["BindZaloAccountCommandHandler"]
