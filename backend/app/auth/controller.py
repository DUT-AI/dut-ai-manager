"""
Auth Web Controller — API routes for authentication.
"""

from typing import Any

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Cookie, Response

from app.auth.application import (
    AuthenticateUseCase,
    AuthenticateZaloPhoneUseCase,
    ChangePasswordRequest,
    ChangePasswordUseCase,
    ForgotPasswordRequest,
    ForgotPasswordUseCase,
    GetMeUseCase,
    LoginRequest,
    RefreshTokenRequest,
    RefreshTokenUseCase,
    TokenResponse,
    UserReponseMe,
    ZaloPhoneLoginRequest,
)
from app.core.config import settings
from app.core.deps import CurrentUser
from app.shared.application.response import ApiResponse, BadRequestException

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
) -> None:
    """Set unified auth cookies scoped to parent domain for True SSO."""
    cookie_domain = settings.effective_cookie_domain
    if cookie_domain:
        # Expire any legacy host-only cookies so the browser never sends duplicate tokens.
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
    uc: FromDishka[AuthenticateUseCase],
):
    """Authenticate user and return tokens."""
    user, access_token, rf_token = uc.execute(request.email, request.password)

    # Set cookies
    _set_auth_cookies(response, access_token, rf_token)

    token_data = TokenResponse(access_token=access_token, refresh_token=rf_token)

    return ApiResponse.success(data=token_data, message="Đăng nhập thành công")


@router.post("/zalo-phone-login", response_model=ApiResponse[TokenResponse])
@inject
async def zalo_phone_login(
    request: ZaloPhoneLoginRequest,
    response: Response,
    uc: FromDishka[AuthenticateZaloPhoneUseCase],
):
    """Authenticate user via Zalo Mini App phone token and return tokens."""
    user, access_token, rf_token = uc.execute(
        request.phone_token, request.zalo_access_token
    )

    # Set cookies
    _set_auth_cookies(response, access_token, rf_token)

    token_data = TokenResponse(access_token=access_token, refresh_token=rf_token)

    return ApiResponse.success(data=token_data, message="Đăng nhập Zalo thành công")


@router.post("/refresh", response_model=ApiResponse)
@inject
async def refresh_token(
    response: Response,
    uc: FromDishka[RefreshTokenUseCase],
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
        raise BadRequestException(
            status_code=401, message="Refresh token is missing"
        )

    access_token, new_refresh_token = uc.execute(token)

    # Set cookies
    _set_auth_cookies(response, access_token, new_refresh_token)

    return ApiResponse.success(
        data=TokenResponse(access_token=access_token, refresh_token=new_refresh_token)
    )


@router.get("/me", response_model=ApiResponse[UserReponseMe])
@inject
async def get_me(
    current_user: CurrentUser,
    uc: FromDishka[GetMeUseCase],
):
    """Get current user info."""
    user = uc.execute(user_id=current_user.user_id)
    return ApiResponse.success(
        data=user,
        message="Success fetching current user data",
    )


@router.post("/change-password", response_model=ApiResponse)
@inject
async def change_password(
    request: ChangePasswordRequest,
    current_user: CurrentUser,
    uc: FromDishka[ChangePasswordUseCase],
):
    """Change user password."""
    uc.execute(
        user_id=current_user.user_id,
        old_password=request.old_password,
        new_password=request.new_password,
        confirm_password=request.confirm_password,
    )
    return ApiResponse.success(message="Đổi mật khẩu thành công", data=None)


@router.post("/logout", response_model=ApiResponse)
async def logout(response: Response):
    """Logout by clearing cookies across parent domain."""
    _clear_auth_cookies(response)
    return ApiResponse.success(message="Successfully logged out", data=None)


@router.post("/forgot-password", response_model=ApiResponse)
@inject
async def forgot_password(
    request: ForgotPasswordRequest,
    uc: FromDishka[ForgotPasswordUseCase],
):
    """Reset password and send reset email."""
    await uc.execute(request.email)
    return ApiResponse.success(
        message="Chúng tôi đã gửi mật khẩu mới vào email của bạn", data=None
    )
