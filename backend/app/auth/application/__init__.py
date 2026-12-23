"""Auth application layer exports."""

from app.auth.application.commands import (
    AuthenticateCommandHandler,
    AuthenticateZaloPhoneCommandHandler,
    ChangePasswordCommandHandler,
    CreateAccountCommandHandler,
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
    UserResponseMe,
    ZaloPhoneLoginRequest,
)
from app.auth.application.event_handlers import (
    OnAccountCreatedNotificationHandler,
    OnPasswordResetNotificationHandler,
    OnUserRegisteredHandler,
)
from app.auth.application.queries import GetMeQueryHandler

__all__ = [
    "AuthenticateCommandHandler",
    "AuthenticateZaloPhoneCommandHandler",
    "ChangePasswordCommandHandler",
    "CreateAccountCommandHandler",
    "ForgotPasswordCommandHandler",
    "GetMeQueryHandler",
    "OnAccountCreatedNotificationHandler",
    "OnPasswordResetNotificationHandler",
    "OnUserRegisteredHandler",
    "RefreshTokenCommandHandler",
    "ChangePasswordRequest",
    "ForgotPasswordRequest",
    "LoginRequest",
    "RefreshTokenRequest",
    "TokenResponse",
    "UserReponseMe",
    "UserResponseMe",
    "ZaloPhoneLoginRequest",
]
