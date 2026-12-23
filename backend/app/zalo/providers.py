"""Dishka provider for the ``zalo`` module (Tier 8)."""

from __future__ import annotations

from dishka import Provider, Scope, provide

from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort, UserZaloLinkPort
from app.zalo.application.commands import (
    BindZaloAccountCommandHandler,
    GenerateBotBindCodeCommandHandler,
    HandleBotWebhookCommandHandler,
    HandleMiniAppWebhookCommandHandler,
)
from app.zalo.application.queries import GetZaloLoginUrlQueryHandler
from app.zalo.contracts import ZaloMessagingPort
from app.zalo.infrastructure.messaging_port import ZaloMessagingAdapter
from app.zalo.infrastructure.zalo_bot_client import ZaloBotClient
from app.zalo.infrastructure.zalo_client import ZaloClient


class ZaloProvider(Provider):
    """Wires Zalo clients, messaging port and CQRS handlers."""

    @provide(scope=Scope.APP)
    def zalo_client(self) -> ZaloClient:
        return ZaloClient()

    @provide(scope=Scope.APP)
    def zalo_bot_client(self) -> ZaloBotClient:
        return ZaloBotClient()

    @provide(scope=Scope.REQUEST)
    def zalo_messaging_adapter(
        self,
        user_query: UserQueryPort,
        zalo_client: ZaloClient,
        zalo_bot_client: ZaloBotClient,
    ) -> ZaloMessagingAdapter:
        return ZaloMessagingAdapter(user_query, zalo_client, zalo_bot_client)

    @provide(scope=Scope.REQUEST)
    def zalo_messaging_port(
        self, adapter: ZaloMessagingAdapter
    ) -> ZaloMessagingPort:
        return adapter

    @provide(scope=Scope.REQUEST)
    def get_zalo_login_url_handler(self) -> GetZaloLoginUrlQueryHandler:
        return GetZaloLoginUrlQueryHandler()

    @provide(scope=Scope.REQUEST)
    def bind_zalo_account_handler(
        self,
        zalo_client: ZaloClient,
        zalo_link_port: UserZaloLinkPort,
        uow: AsyncUnitOfWork,
    ) -> BindZaloAccountCommandHandler:
        return BindZaloAccountCommandHandler(
            zalo_client, zalo_link_port, uow
        )

    @provide(scope=Scope.REQUEST)
    def generate_bot_bind_code_handler(
        self,
        zalo_link_port: UserZaloLinkPort,
        uow: AsyncUnitOfWork,
    ) -> GenerateBotBindCodeCommandHandler:
        return GenerateBotBindCodeCommandHandler(zalo_link_port, uow)

    @provide(scope=Scope.REQUEST)
    def handle_bot_webhook_handler(
        self,
        zalo_link_port: UserZaloLinkPort,
        bot_client: ZaloBotClient,
        uow: AsyncUnitOfWork,
    ) -> HandleBotWebhookCommandHandler:
        return HandleBotWebhookCommandHandler(
            zalo_link_port, bot_client, uow
        )

    @provide(scope=Scope.REQUEST)
    def handle_miniapp_webhook_handler(
        self, bot_client: ZaloBotClient
    ) -> HandleMiniAppWebhookCommandHandler:
        return HandleMiniAppWebhookCommandHandler(bot_client)


__all__ = ["ZaloProvider"]
