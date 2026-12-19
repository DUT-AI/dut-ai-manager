"""AuthenticateZaloPhoneCommandHandler — async Zalo Mini App phone login."""

from __future__ import annotations

from typing import cast

import httpx

from app.auth.application.dtos import TokenResponse
from app.auth.domain.token_service import TokenService, TokenSubject
from app.core.config import settings
from app.rbac.contracts import RbacQueryPort
from app.shared.domain.exceptions import (
    AuthenticationRequiredError,
    EntityNotFoundError,
    ValidationDomainError,
)
from app.user.contracts import UserQueryPort


class AuthenticateZaloPhoneCommandHandler:
    def __init__(
        self,
        user_query: UserQueryPort,
        rbac_query: RbacQueryPort,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._user_query = user_query
        self._rbac_query = rbac_query
        self._http_client = http_client

    async def _resolve_phone_number(
        self, phone_token: str, zalo_access_token: str | None = None
    ) -> str:
        app_secret = settings.ZALO_APP_SECRET
        access_token = zalo_access_token or settings.ZALO_OA_ACCESS_TOKEN
        headers: dict[str, str] = {}
        if access_token:
            headers["access_token"] = access_token
        if app_secret:
            headers["secret_key"] = app_secret

        url = "https://graph.zalo.me/v2.0/me/info"
        try:
            if self._http_client is not None:
                response = await self._http_client.get(
                    url, headers=headers, params={"code": phone_token}
                )
            else:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.get(
                        url, headers=headers, params={"code": phone_token}
                    )
            response.raise_for_status()
            raw_data = response.json()
            if not isinstance(raw_data, dict):
                raise ValidationDomainError(
                    "Phản hồi Zalo API giải mã SĐT không hợp lệ"
                )
            data = cast(dict[str, object], raw_data)
        except ValidationDomainError:
            raise
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise ValidationDomainError(
                "Lỗi khi kết nối Zalo API giải mã SĐT"
            ) from exc

        if data.get("error") == 0 and isinstance(data.get("data"), dict):
            nested = cast(dict[str, object], data["data"])
            number = nested.get("number")
            if number:
                raw_number = str(number)
                if raw_number.startswith("84"):
                    raw_number = "0" + raw_number[2:]
                return raw_number

        message = data.get("message") or "Không thể xác thực số điện thoại Zalo"
        raise ValidationDomainError(str(message))

    async def execute(
        self, phone_token: str, zalo_access_token: str | None = None
    ) -> TokenResponse:
        phone_number = await self._resolve_phone_number(
            phone_token, zalo_access_token
        )
        candidates = [phone_number]
        if phone_number.startswith("0"):
            candidates.append("84" + phone_number[1:])
        elif phone_number.startswith("84"):
            candidates.append("0" + phone_number[2:])

        summary = await self._user_query.get_summary_by_phone_numbers(candidates)
        if summary is None:
            raise EntityNotFoundError(
                f"Số điện thoại {phone_number} chưa được đăng ký tài khoản",
                details={"phone_number": phone_number},
            )
        if not summary.is_active:
            raise AuthenticationRequiredError("Tài khoản đã bị vô hiệu hóa")

        authorization = await self._rbac_query.get_user_authorization(summary.id)
        subject = TokenSubject(
            user_id=summary.id,
            name=summary.name,
            email=summary.email,
            timezone=summary.timezone,
            role_names=list(authorization.role_names),
            avatar_url=summary.avatar_url,
            permissions=sorted(authorization.permissions),
        )
        access_token, refresh_token = TokenService.create_tokens(subject)
        return TokenResponse(
            access_token=access_token, refresh_token=refresh_token
        )


__all__ = ["AuthenticateZaloPhoneCommandHandler"]
