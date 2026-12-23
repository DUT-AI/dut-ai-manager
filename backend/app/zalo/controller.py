"""Thin async FastAPI router for the ``zalo`` module."""

from __future__ import annotations

from typing import cast

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Request

from app.core.deps import CurrentUser
from app.shared.application.response import ApiResponse
from app.zalo.application.commands import (
    BindZaloAccountCommandHandler,
    GenerateBotBindCodeCommandHandler,
    HandleBotWebhookCommandHandler,
    HandleMiniAppWebhookCommandHandler,
)
from app.zalo.application.queries import GetZaloLoginUrlQueryHandler
from app.zalo.schemas import (
    ZaloBindCodeResponse,
    ZaloBindRequest,
    ZaloBotWebhookPayload,
    ZaloLoginUrlResponse,
    ZaloProfileDto,
)

router = APIRouter(prefix="/zalo", tags=["Zalo"])


@router.get("/login-url", response_model=ApiResponse[ZaloLoginUrlResponse])
@inject
async def get_zalo_login_url(
    handler: FromDishka[GetZaloLoginUrlQueryHandler],
    _current_user: CurrentUser,
):
    data = await handler.execute()
    return ApiResponse.success(
        data=data, message="Tạo Zalo Login URL thành công"
    )


@router.post("/bind", response_model=ApiResponse[ZaloProfileDto])
@inject
async def bind_zalo(
    data: ZaloBindRequest,
    handler: FromDishka[BindZaloAccountCommandHandler],
    current_user: CurrentUser,
):
    profile = await handler.execute(data, current_user)
    return ApiResponse.success(
        data=profile, message="Liên kết tài khoản Zalo thành công"
    )


@router.get("/bot/generate-bind-code", response_model=ApiResponse[ZaloBindCodeResponse])
@inject
async def generate_zalo_bot_bind_code(
    handler: FromDishka[GenerateBotBindCodeCommandHandler],
    current_user: CurrentUser,
):
    bind_code = await handler.execute(current_user)
    return ApiResponse.success(data=bind_code)


@router.post("/bot/webhook")
@inject
async def zalo_bot_webhook(
    body: ZaloBotWebhookPayload,
    handler: FromDishka[HandleBotWebhookCommandHandler],
):
    return await handler.execute(body)


@router.get("/webhook")
@router.get("/miniapp/webhook")
async def zalo_miniapp_webhook_health():
    return {"error": 0, "message": "Zalo Mini App Webhook is active"}


@router.post("/webhook")
@router.post("/miniapp/webhook")
@inject
async def zalo_miniapp_webhook(
    request: Request,
    handler: FromDishka[HandleMiniAppWebhookCommandHandler],
):
    raw_body = await request.json()
    body: dict[str, object] = (
        cast(dict[str, object], raw_body) if isinstance(raw_body, dict) else {}
    )
    headers: dict[str, str] = dict(request.headers)
    return await handler.execute(headers, body)


__all__ = ["router"]
