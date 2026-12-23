"""Thin FastAPI router for meeting CRUD, seats, capacity and SSE."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import MeetingPermission
from app.meeting.application.commands import (
    CreateMeetingCommandHandler,
    DeleteMeetingCommandHandler,
    UpdateMeetingCommandHandler,
)
from app.meeting.application.queries import (
    CalculateCurrentCapacityQueryHandler,
    GetMeetingByIdQueryHandler,
    GetUpcomingMeetingsWithSeatsQueryHandler,
    ListMeetingsQueryHandler,
)
from app.meeting.application.sse_broker import SseBroker
from app.meeting.controllers.dependencies import check_meeting_ownership
from app.meeting.domain.value_objects import CapacityMonitor
from app.meeting.schemas import (
    MeetingCreate,
    MeetingDetailResponse,
    MeetingResponse,
    MeetingSeatAvailabilityDto,
    MeetingUpdate,
)
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta

router = APIRouter(prefix="/meetings", tags=["Meetings"])

RequireMeetingRead = Annotated[
    CurrentUser, Depends(PermissionChecker(MeetingPermission.READ))
]
RequireMeetingCreate = Annotated[
    CurrentUser, Depends(PermissionChecker(MeetingPermission.CREATE))
]
RequireMeetingUpdate = Annotated[
    CurrentUser, Depends(PermissionChecker(MeetingPermission.UPDATE))
]
RequireMeetingDelete = Annotated[
    CurrentUser, Depends(PermissionChecker(MeetingPermission.DELETE))
]


@router.get(
    "/available-seats", response_model=ApiResponse[list[MeetingSeatAvailabilityDto]]
)
@inject
async def get_upcoming_meetings_with_seats(
    handler: FromDishka[GetUpcomingMeetingsWithSeatsQueryHandler],
    current_user: CurrentUser,
    from_date: datetime | None = None,
):
    results = await handler.execute(
        from_date=from_date, user_id=current_user.id
    )
    return ApiResponse.success(data=results)


@router.post(
    "", response_model=ApiResponse[MeetingResponse], status_code=status.HTTP_201_CREATED
)
@inject
async def create_meeting(
    data: MeetingCreate,
    handler: FromDishka[CreateMeetingCommandHandler],
    current_user: RequireMeetingCreate,
):
    meeting = await handler.execute(
        data=data, creator_id=current_user.user_id
    )
    return ApiResponse.success(
        data=meeting,
        message="Meeting created successfully",
        status_code=status.HTTP_201_CREATED,
    )


@router.get("", response_model=ApiResponse[list[MeetingResponse]])
@inject
async def get_meetings(
    handler: FromDishka[ListMeetingsQueryHandler],
    _: RequireMeetingRead,
    pagination: Annotated[PaginationParams, Depends()],
    start_date: date | None = None,
    end_date: date | None = None,
):
    meetings, total = await handler.execute(
        page=pagination.page,
        page_size=pagination.page_size,
        start_date=start_date,
        end_date=end_date,
    )
    is_calendar_view = start_date is not None and end_date is not None
    meta = (
        None
        if is_calendar_view
        else PaginationMeta.create(
            page=pagination.page,
            page_size=pagination.page_size,
            total=total,
        )
    )
    return ApiResponse.success(
        data=meetings,
        message="Meetings retrieved successfully",
        pagination=meta,
    )


async def _capacity(handler: CalculateCurrentCapacityQueryHandler) -> CapacityMonitor:
    return await handler.execute()


@router.get("/capacity", response_model=ApiResponse[CapacityMonitor])
@router.get("/capacity/status", response_model=ApiResponse[CapacityMonitor])
@router.get("/capacity/forecast", response_model=ApiResponse[CapacityMonitor])
@inject
async def get_capacity_status(
    handler: FromDishka[CalculateCurrentCapacityQueryHandler],
):
    monitor = await _capacity(handler)
    return ApiResponse.success(data=monitor)


@router.get("/sse")
@router.get("/events/stream")
@inject
async def stream_meeting_events(broker: FromDishka[SseBroker]):
    return StreamingResponse(
        broker.subscribe(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{meeting_id}", response_model=ApiResponse[MeetingDetailResponse])
@inject
async def get_meeting(
    meeting_id: int,
    handler: FromDishka[GetMeetingByIdQueryHandler],
    _: RequireMeetingRead,
):
    meeting = await handler.execute(meeting_id)
    return ApiResponse.success(
        data=meeting, message="Meeting retrieved successfully"
    )


@router.put("/{meeting_id}", response_model=ApiResponse[MeetingResponse])
@inject
async def update_meeting(
    meeting_id: int,
    data: MeetingUpdate,
    handler: FromDishka[UpdateMeetingCommandHandler],
    current_user: RequireMeetingUpdate,
    _: Annotated[None, Depends(check_meeting_ownership)],
):
    meeting = await handler.execute(meeting_id=meeting_id, data=data)
    return ApiResponse.success(
        data=meeting, message="Meeting updated successfully"
    )


@router.delete("/{meeting_id}", response_model=ApiResponse[bool])
@inject
async def delete_meeting(
    meeting_id: int,
    handler: FromDishka[DeleteMeetingCommandHandler],
    _: RequireMeetingDelete,
    _ownership: Annotated[None, Depends(check_meeting_ownership)],
):
    result = await handler.execute(meeting_id=meeting_id)
    return ApiResponse.success(
        data=result, message="Meeting deleted successfully"
    )


__all__ = ["router"]
