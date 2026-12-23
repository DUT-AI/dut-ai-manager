"""Notification infrastructure exports (Phase 2 async core).

Legacy synchronous adapters are intentionally no longer re-exported: business
modules are reconnected in Phases 3-6.
"""

from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncInAppNotificationStore,
    AsyncNotificationChannel,
    AsyncNotificationDispatcher,
    SqlAlchemyAsyncInAppNotificationStore,
)
from app.shared.infrastructure.notification.channel import (
    ChannelDeliveryResult,
    ChannelType,
    DispatchResult,
    NotificationChannel,
)

__all__ = [
    "AsyncInAppNotificationStore",
    "AsyncNotificationChannel",
    "AsyncNotificationDispatcher",
    "ChannelDeliveryResult",
    "ChannelType",
    "DispatchResult",
    "NotificationChannel",
    "SqlAlchemyAsyncInAppNotificationStore",
]
