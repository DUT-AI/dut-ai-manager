"""Thin async FastAPI router for the ``reminder`` module."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, Query

from app.core.deps import CurrentUser
from app.reminder.application.commands import (
    CleanExpiredNotificationsCommandHandler,
    DeleteAllReadNotificationsCommandHandler,
    DeleteNotificationCommandHandler,
    MarkAllNotificationsReadCommandHandler,
    MarkNotificationReadCommandHandler,
    RegisterPushSubscriptionCommandHandler,
    ScanAndSendRemindersCommandHandler,
    SendWebPushCommandHandler,
    UnregisterPushSubscriptionCommandHandler,
)
from app.reminder.application.dtos import (
    NotificationDto,
    PushPublicKeyDto,
    PushSubscriptionRequestDto,
    PushSubscriptionResponseDto,
    TestPushResponseDto,
    TriggerReminderScanResponseDto,
    UnreadCountDto,
    UnregisterPushSubscriptionRequestDto,
)
from app.reminder.application.ports import WebPushPort
from app.reminder.application.queries import (
    GetUnreadCountQueryHandler,
    ListMyNotificationsQueryHandler,
)
from app.reminder.domain.entity import NotificationCategory
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.post("/trigger", response_model=ApiResponse[TriggerReminderScanResponseDto])
@inject
async def trigger_reminder_scan(
    handler: FromDishka[ScanAndSendRemindersCommandHandler],
    _current_user: CurrentUser,
    dry_run: bool = False,
):
    result = await handler.execute(dry_run=dry_run)
    return ApiResponse.success(
        data=result, message="Quét và gửi nhắc nhở thành công"
    )


@router.get("/my", response_model=ApiResponse[list[NotificationDto]])
@inject
async def get_my_notifications(
    handler: FromDishka[ListMyNotificationsQueryHandler],
    current_user: CurrentUser,
    pagination: Annotated[PaginationParams, Depends()],
    category: NotificationCategory | None = Query(default=None),
    is_read: bool | None = Query(default=None),
):
    items, total = await handler.execute(
        current_user,
        category=category,
        is_read=is_read,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    meta = PaginationMeta.create(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
    )
    return ApiResponse.success(
        data=items,
        pagination=meta,
        message="Lấy danh sách thông báo thành công",
    )


@router.get("/unread-count", response_model=ApiResponse[UnreadCountDto])
@inject
async def get_unread_count(
    handler: FromDishka[GetUnreadCountQueryHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(current_user)
    return ApiResponse.success(
        data=result, message="Lấy số thông báo chưa đọc thành công"
    )


@router.patch("/{id}/read", response_model=ApiResponse[NotificationDto | None])
@inject
async def mark_as_read(
    id: int,
    handler: FromDishka[MarkNotificationReadCommandHandler],
    current_user: CurrentUser,
):
    item = await handler.execute(id, current_user)
    return ApiResponse.success(
        data=item, message="Đánh dấu đã đọc thành công"
    )


@router.post("/read-all", response_model=ApiResponse[int])
@inject
async def mark_all_as_read(
    handler: FromDishka[MarkAllNotificationsReadCommandHandler],
    current_user: CurrentUser,
):
    count = await handler.execute(current_user)
    return ApiResponse.success(
        data=count, message=f"Đã đánh dấu {count} thông báo là đã đọc"
    )


@router.delete("/read-all", response_model=ApiResponse[int])
@inject
async def delete_all_read_notifications(
    handler: FromDishka[DeleteAllReadNotificationsCommandHandler],
    current_user: CurrentUser,
):
    deleted_count = await handler.execute(current_user)
    return ApiResponse.success(
        data=deleted_count,
        message=f"Đã xóa {deleted_count} thông báo đã đọc",
    )


@router.delete("/{id}", response_model=ApiResponse[bool])
@inject
async def delete_notification(
    id: int,
    handler: FromDishka[DeleteNotificationCommandHandler],
    current_user: CurrentUser,
):
    success = await handler.execute(id, current_user)
    if not success:
        raise EntityNotFoundError(
            "Không tìm thấy thông báo hoặc bạn không có quyền xóa",
            details={"notification_id": id},
        )
    return ApiResponse.success(data=True, message="Xóa thông báo thành công")


@router.post("/housekeeping", response_model=ApiResponse[int])
@inject
async def trigger_notifications_housekeeping(
    handler: FromDishka[CleanExpiredNotificationsCommandHandler],
    _current_user: CurrentUser,
    retention_days: int = Query(30, ge=1, le=365),
):
    deleted_count = await handler.execute(retention_days=retention_days)
    return ApiResponse.success(
        data=deleted_count,
        message=(
            f"Đã dọn dẹp {deleted_count} thông báo đã đọc quá hạn "
            f"{retention_days} ngày"
        ),
    )


@router.get("/push-public-key", response_model=ApiResponse[PushPublicKeyDto])
@inject
async def get_push_public_key(web_push: FromDishka[WebPushPort]):
    public_key = web_push.get_public_key()
    if not public_key:
        raise ValidationDomainError("Máy chủ chưa được cấu hình VAPID keys")
    return ApiResponse.success(
        data=PushPublicKeyDto(public_key=public_key),
        message="Lấy VAPID Public Key thành công",
    )


@router.post(
    "/push-subscriptions", response_model=ApiResponse[PushSubscriptionResponseDto]
)
@inject
async def register_push_subscription(
    body: PushSubscriptionRequestDto,
    handler: FromDishka[RegisterPushSubscriptionCommandHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(body, current_user)
    return ApiResponse.success(
        data=result,
        message="Đăng ký thiết bị nhận thông báo đẩy thành công",
    )


@router.delete("/push-subscriptions", response_model=ApiResponse[None])
@inject
async def unregister_push_subscription(
    body: UnregisterPushSubscriptionRequestDto,
    handler: FromDishka[UnregisterPushSubscriptionCommandHandler],
    current_user: CurrentUser,
):
    await handler.execute(body, current_user)
    return ApiResponse.success(
        data=None,
        message="Đã hủy đăng ký nhận thông báo trên thiết bị này",
    )


@router.post("/test-push", response_model=ApiResponse[TestPushResponseDto])
@inject
async def test_push_notification(
    handler: FromDishka[SendWebPushCommandHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(current_user)
    return ApiResponse.success(
        data=result,
        message=(
            f"Đã gửi thông báo thử nghiệm tới {result.sent_count} thiết bị đang hoạt động"
        ),
    )


__all__ = ["router"]
