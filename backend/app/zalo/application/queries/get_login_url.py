"""GetZaloLoginUrlQueryHandler — build a PKCE Zalo OAuth login URL."""

from __future__ import annotations

import base64
import hashlib
import secrets
import urllib.parse

from app.core.config import settings
from app.zalo.domain.entity import ZaloOAuthState
from app.zalo.schemas import ZaloLoginUrlResponse


class GetZaloLoginUrlQueryHandler:
    async def execute(self) -> ZaloLoginUrlResponse:
        code_verifier = secrets.token_urlsafe(32)
        digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
        code_challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        callback_url = f"{settings.FRONTEND_HOST}/auth/zalo/callback"
        encoded_callback_url = urllib.parse.quote(callback_url, safe="")
        login_url = (
            "https://oauth.zaloapp.com/v4/permission"
            f"?app_id={settings.ZALO_APP_ID}"
            f"&redirect_uri={encoded_callback_url}"
            f"&code_challenge={code_challenge}"
            f"&state={secrets.token_urlsafe(8)}"
        )
        state = ZaloOAuthState(
            code_verifier=code_verifier,
            code_challenge=code_challenge,
            login_url=login_url,
        )
        return ZaloLoginUrlResponse(
            login_url=state.login_url, code_verifier=state.code_verifier
        )


__all__ = ["GetZaloLoginUrlQueryHandler"]
