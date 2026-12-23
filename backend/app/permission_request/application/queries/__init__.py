"""Permission request query handlers."""

from app.permission_request.application.queries.get_permission_request_detail import (
    GetPermissionRequestDetailQueryHandler,
)
from app.permission_request.application.queries.list_permission_requests import (
    ListPermissionRequestsQueryHandler,
)

__all__ = [
    "GetPermissionRequestDetailQueryHandler",
    "ListPermissionRequestsQueryHandler",
]
