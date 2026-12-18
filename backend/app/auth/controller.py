"""Thin FastAPI router for the ``auth`` module."""

from __future__ import annotations

from typing import Any

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Cookie, Response

from app.auth.application.commands import (
    AuthenticateCommandHandler,
    AuthenticateZaloPhoneCommandHandler,
    ChangePasswordCommandHandler,
    ForgotPasswordCommandHandler,
    RefreshTokenCommandHandler,
)
from app.auth.application.dtos import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserReponseMe,
    ZaloPhoneLoginRequest,
)
from app.auth.application.queries import GetMeQueryHandler
from app.core.config import settings
from app.core.deps import CurrentUser
from app.shared.application.response import ApiResponse
from app.shared.domain.exceptions import AuthenticationRequiredError

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
) -> None:
    """Set unified auth cookies scoped to parent domain for True SSO."""
    cookie_domain = settings.effective_cookie_domain
    if cookie_domain:
        response.delete_cookie(key="access_token", path="/")
        response.delete_cookie(key="refresh_token", path="/")

    kwargs: dict[str, Any] = {
        "httponly": True,
        "secure": settings.is_cookie_secure,
        "samesite": "lax",
        "path": "/",
    }
    if cookie_domain:
        kwargs["domain"] = cookie_domain

    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **kwargs,
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        max_age=7 * 24 * 60 * 60,
        **kwargs,
    )


def _clear_auth_cookies(response: Response) -> None:
    """Clear auth cookies across both host-only and configured parent domain."""
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")
    cookie_domain = settings.effective_cookie_domain
    if cookie_domain:
        response.delete_cookie(key="access_token", path="/", domain=cookie_domain)
        response.delete_cookie(key="refresh_token", path="/", domain=cookie_domain)


@router.post("/login", response_model=ApiResponse[TokenResponse])
@inject
async def login(
    request: LoginRequest,
    response: Response,
    handler: FromDishka[AuthenticateCommandHandler],
):
    """Authenticate user and return tokens."""
    token_data = await handler.execute(request.email, request.password)
    _set_auth_cookies(response, token_data.access_token, token_data.refresh_token)
    return ApiResponse.success(data=token_data, message="Đăng nhập thành công")


@router.post("/zalo-phone-login", response_model=ApiResponse[TokenResponse])
@inject
async def zalo_phone_login(
    request: ZaloPhoneLoginRequest,
    response: Response,
    handler: FromDishka[AuthenticateZaloPhoneCommandHandler],
):
    """Authenticate user via Zalo Mini App phone token and return tokens."""
    token_data = await handler.execute(
        request.phone_token, request.zalo_access_token
    )
    _set_auth_cookies(response, token_data.access_token, token_data.refresh_token)
    return ApiResponse.success(
        data=token_data, message="Đăng nhập Zalo thành công"
    )


@router.post("/refresh", response_model=ApiResponse[TokenResponse])
@inject
async def refresh_token(
    response: Response,
    handler: FromDishka[RefreshTokenCommandHandler],
    request_data: RefreshTokenRequest | None = None,
    refresh_token_cookie: str | None = Cookie(None, alias="refresh_token"),
):
    """Refresh tokens with a valid refresh token."""
    token = None
    if request_data and request_data.refresh_token:
        token = request_data.refresh_token
    else:
        token = refresh_token_cookie

    if not token:
        raise AuthenticationRequiredError("Refresh token is missing")

    token_data = await handler.execute(token)
    _set_auth_cookies(response, token_data.access_token, token_data.refresh_token)
    return ApiResponse.success(data=token_data, message="Token refreshed successfully")


@router.get("/me", response_model=ApiResponse[UserReponseMe])
@inject
async def get_me(
    current_user: CurrentUser,
    handler: FromDishka[GetMeQueryHandler],
):
    """Get current user info."""
    user = await handler.execute(user_id=current_user.user_id)
    return ApiResponse.success(
        data=user,
        message="Success fetching current user data",
    )


@router.post("/change-password", response_model=ApiResponse[bool])
@inject
async def change_password(
    request: ChangePasswordRequest,
    current_user: CurrentUser,
    handler: FromDishka[ChangePasswordCommandHandler],
):
    """Change user password."""
    changed = await handler.execute(
        user_id=current_user.user_id,
        old_password=request.old_password,
        new_password=request.new_password,
        confirm_password=request.confirm_password,
    )
    return ApiResponse.success(
        data=changed, message="Đổi mật khẩu thành công"
    )


@router.post("/logout", response_model=ApiResponse[bool])
async def logout(response: Response):
    """Logout by clearing cookies across parent domain."""
    _clear_auth_cookies(response)
    return ApiResponse.success(
        data=True, message="Successfully logged out"
    )


@router.post("/forgot-password", response_model=ApiResponse[bool])
@inject
async def forgot_password(
    request: ForgotPasswordRequest,
    handler: FromDishka[ForgotPasswordCommandHandler],
):
    """Reset password and send reset email."""
    reset = await handler.execute(request.email)
    return ApiResponse.success(
        data=reset,
        message="Chúng tôi đã gửi mật khẩu mới vào email của bạn",
    )
