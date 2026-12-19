"""Zalo command handlers."""

from app.zalo.application.commands.bind_zalo_account import (
    BindZaloAccountCommandHandler,
)
from app.zalo.application.commands.generate_bot_bind_code import (
    GenerateBotBindCodeCommandHandler,
)
from app.zalo.application.commands.handle_bot_webhook import (
    HandleBotWebhookCommandHandler,
)
from app.zalo.application.commands.handle_miniapp_webhook import (
    HandleMiniAppWebhookCommandHandler,
)

__all__ = [
    "BindZaloAccountCommandHandler",
    "GenerateBotBindCodeCommandHandler",
    "HandleBotWebhookCommandHandler",
    "HandleMiniAppWebhookCommandHandler",
]
