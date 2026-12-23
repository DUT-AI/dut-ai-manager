"""Pure domain exceptions for Web Push delivery."""


class WebPushServiceException(Exception):
    """Base failure for Web Push delivery."""


class DeadTokenException(WebPushServiceException):
    """Expired or unsubscribed endpoint (HTTP 404/410)."""


__all__ = ["DeadTokenException", "WebPushServiceException"]
