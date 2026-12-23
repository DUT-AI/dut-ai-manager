"""Frozen schemas for the ``zalo`` module."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ZaloLoginUrlResponse(_FrozenDto):
    login_url: str
    code_verifier: str


class ZaloBindRequest(_FrozenDto):
    oauth_code: str
    code_verifier: str


class ZaloBindCodeResponse(_FrozenDto):
    bind_code: str


class ZaloProfileDto(_FrozenDto):
    id: str
    name: str = ""


class ZaloBotChatPayload(_FrozenDto):
    id: str | None = None


class ZaloBotSenderPayload(_FrozenDto):
    id: str | None = None


class ZaloBotMessagePayload(_FrozenDto):
    text: str | None = None
    chat: ZaloBotChatPayload | None = None
    sender: ZaloBotSenderPayload | None = Field(default=None, alias="from")


class ZaloBotWebhookPayload(_FrozenDto):
    event_name: str = ""
    text: str | None = None
    message: ZaloBotMessagePayload | None = None
    sender: ZaloBotSenderPayload | None = None


__all__ = [
    "ZaloBindCodeResponse",
    "ZaloBindRequest",
    "ZaloBotChatPayload",
    "ZaloBotMessagePayload",
    "ZaloBotSenderPayload",
    "ZaloBotWebhookPayload",
    "ZaloLoginUrlResponse",
    "ZaloProfileDto",
]
