"""Async Zalo API client using ``httpx.AsyncClient``."""

from __future__ import annotations

from typing import cast

import httpx
from loguru import logger

from app.core.config import settings
from app.shared.domain.exceptions import DomainError, ValidationDomainError
from app.zalo.domain.entity import ZaloProfile


class ZaloClient:
    """Async client for Zalo OAuth, Graph API and Official Account messaging."""

    def __init__(self) -> None:
        self.oauth_url = "https://oauth.zaloapp.com/v4/access_token"
        self.graph_url = "https://graph.zalo.me/v2.0/me"
        self.oa_msg_url = "https://openapi.zalo.me/v3.0/oa/message/cs"

    async def get_access_token(
        self, oauth_code: str, code_verifier: str
    ) -> str:
        headers = {
            "secret_key": settings.ZALO_APP_SECRET,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        payload = {
            "app_id": settings.ZALO_APP_ID,
            "grant_type": "authorization_code",
            "code": oauth_code,
            "code_verifier": code_verifier,
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.oauth_url, headers=headers, data=payload
                )
        except httpx.HTTPError as exc:
            logger.error(f"Lỗi kết nối Zalo OAuth: {exc}")
            raise DomainError(
                "Không thể kết nối Zalo OAuth",
                details={"reason": "oauth_unreachable"},
            ) from exc

        if response.status_code != 200:
            logger.error(f"Zalo OAuth trả HTTP {response.status_code}")
            raise ValidationDomainError(
                "Lỗi lấy access token Zalo",
                details={"status": response.status_code},
            )
        try:
            data = cast(dict[str, object], response.json())
        except ValueError as exc:
            logger.error("Zalo OAuth trả JSON không hợp lệ")
            raise ValidationDomainError(
                "Phản hồi Zalo OAuth không hợp lệ"
            ) from exc

        token = data.get("access_token")
        if not isinstance(token, str) or not token:
            error_name = data.get("error_name")
            logger.error(
                f"Lỗi lấy access token: {error_name or 'Unknown'}"
            )
            raise ValidationDomainError(
                "Lỗi lấy access token Zalo",
                details={"error_name": str(error_name or "Unknown")},
            )
        return token

    async def get_user_profile(self, access_token: str) -> ZaloProfile:
        headers = {"access_token": access_token}
        params = {"fields": "id,name"}
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    self.graph_url, headers=headers, params=params
                )
        except httpx.HTTPError as exc:
            logger.error(f"Lỗi kết nối Zalo Graph: {exc}")
            raise DomainError(
                "Không thể kết nối Zalo Graph API",
                details={"reason": "graph_unreachable"},
            ) from exc

        if response.status_code != 200:
            logger.error(f"Zalo Graph trả HTTP {response.status_code}")
            raise ValidationDomainError(
                "Lỗi lấy profile Zalo",
                details={"status": response.status_code},
            )
        try:
            data = cast(dict[str, object], response.json())
        except ValueError as exc:
            logger.error("Zalo Graph trả JSON không hợp lệ")
            raise ValidationDomainError(
                "Phản hồi Zalo Graph không hợp lệ"
            ) from exc

        error = data.get("error")
        if error:
            message = data.get("message")
            logger.error(f"Lỗi lấy profile: {message or 'Unknown'}")
            raise ValidationDomainError(
                "Lỗi lấy profile Zalo",
                details={"error": str(error)},
            )
        profile_id = data.get("id")
        if profile_id is None:
            raise ValidationDomainError("Zalo profile thiếu id")
        raw_name = data.get("name")
        name = raw_name if isinstance(raw_name, str) else ""
        return ZaloProfile(id=str(profile_id), name=name)

    async def send_oa_message(
        self, user_id: str, text: str
    ) -> dict[str, object]:
        if not settings.ZALO_OA_ACCESS_TOKEN:
            logger.warning("ZALO_OA_ACCESS_TOKEN chưa được cấu hình")
            return {"error": "Not configured"}
        headers = {
            "access_token": settings.ZALO_OA_ACCESS_TOKEN,
            "Content-Type": "application/json",
        }
        payload = {
            "recipient": {"user_id": user_id},
            "message": {"text": text},
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.oa_msg_url, headers=headers, json=payload
                )
        except httpx.HTTPError as exc:
            logger.error(f"Gửi tin nhắn OA thất bại cho {user_id}: {exc}")
            return {"error": "request_failed"}
        try:
            data = cast(dict[str, object], response.json())
        except ValueError:
            logger.error(f"Phản hồi OA không hợp lệ cho {user_id}")
            return {"error": "invalid_response"}
        if response.status_code != 200 or data.get("error") != 0:
            logger.error(f"Gửi tin nhắn OA thất bại cho {user_id}: {data}")
        return data


__all__ = ["ZaloClient"]
