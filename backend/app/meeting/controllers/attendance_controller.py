"""Thin FastAPI router for attendance endpoints."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import MeetingPermission
from app.meeting.application.commands import (
    BatchCheckInCommandHandler,
    CheckInCommandHandler,
    CheckInWithCardCommandHandler,
    CheckOutCommandHandler,
    UpdateParticipantStatusCommandHandler,
)
from app.meeting.controllers.dependencies import check_meeting_ownership
from app.meeting.schemas import (
    BatchCheckInParticipantsRequest,
    CheckInWithCardRequest,
    CheckOutRequest,
    ParticipantResponse,
    UpdateParticipantStatusRequest,
)
from app.shared.application.response import ApiResponse
from app.utils.text import remove_vietnamese_tones

router = APIRouter(prefix="/meetings", tags=["Meetings"])

RequireCheckIn = Annotated[
    CurrentUser, Depends(PermissionChecker(MeetingPermission.CHECK_IN))
]


async def _card_response(
    handler: CheckInWithCardCommandHandler, card_code: str
) -> Response:
    message, audio_bytes = await handler.execute(card_code=card_code)
    return Response(
        content=audio_bytes,
        media_type="audio/wav",
        headers={
            "Content-Disposition": 'inline; filename="checkin.wav"',
            "X-Message": remove_vietnamese_tones(message),
            "Content-Length": str(len(audio_bytes)),
        },
    )


@router.post("/check-in-with-card")
@router.post("/check-in-card")
@inject
async def check_in_with_card(
    body: CheckInWithCardRequest,
    handler: FromDishka[CheckInWithCardCommandHandler],
    _: RequireCheckIn,
):
    return await _card_response(handler, body.card_code)


async def _check_in_impl(
    handler: CheckInCommandHandler,
    user_ids: list[int],
    image: UploadFile,
    occurred_at: str | None,
    check_in_at: str | None,
    checkin_at: str | None,
    check_in_time: str | None,
    checkin_time: str | None,
    timestamp: str | None,
    client_time: str | None,
    client_event_id: str | None,
    event_id: str | None,
    idempotency_key: str | None,
):
    client_time_val = (
        occurred_at
        or check_in_at
        or checkin_at
        or check_in_time
        or checkin_time
        or timestamp
        or client_time
    )
    idem_key = client_event_id or event_id or idempotency_key
    participants, message = await handler.execute(
        user_ids=user_ids,
        image=image,
        client_time=client_time_val,
        client_event_id=idem_key,
    )
    return ApiResponse.success(data=participants, message=message)


@router.post("/check-in", response_model=ApiResponse[list[ParticipantResponse]])
@router.post(
    "/{meeting_id}/check-in",
    response_model=ApiResponse[list[ParticipantResponse]],
)
@inject
async def check_in(
    handler: FromDishka[CheckInCommandHandler],
    _: RequireCheckIn,
    meeting_id: int | None = None,
    user_ids: list[int] = Form(...),
    image: UploadFile = File(...),
    occurred_at: str | None = Form(None),
    check_in_at: str | None = Form(None),
    checkin_at: str | None = Form(None),
    check_in_time: str | None = Form(None),
    checkin_time: str | None = Form(None),
    timestamp: str | None = Form(None),
    client_time: str | None = Form(None),
    client_event_id: str | None = Form(None),
    event_id: str | None = Form(None),
    idempotency_key: str | None = Form(None),
):
    return await _check_in_impl(
        handler,
        user_ids,
        image,
        occurred_at,
        check_in_at,
        checkin_at,
        check_in_time,
        checkin_time,
        timestamp,
        client_time,
        client_event_id,
        event_id,
        idempotency_key,
    )


@router.post("/check-out", response_model=ApiResponse[list[ParticipantResponse]])
@router.post(
    "/{meeting_id}/check-out", response_model=ApiResponse[list[ParticipantResponse]]
)
@inject
async def check_out(
    data: CheckOutRequest,
    handler: FromDishka[CheckOutCommandHandler],
    _: RequireCheckIn,
    meeting_id: int | None = None,
):
    participants = await handler.execute(
        user_id=data.user_id,
        client_time=data.get_client_time(),
        client_event_id=data.get_idempotency_key(),
    )
    return ApiResponse.success(
        data=participants, message="Checkout thành công"
    )


@router.put(
    "/{meeting_id}/participants/{user_id}/status",
    response_model=ApiResponse[ParticipantResponse],
)
@inject
async def update_participant_status(
    meeting_id: int,
    user_id: int,
    data: UpdateParticipantStatusRequest,
    handler: FromDishka[UpdateParticipantStatusCommandHandler],
    _current_user: CurrentUser,
    _: Annotated[None, Depends(check_meeting_ownership)],
):
    participant = await handler.execute(
        meeting_id=meeting_id, user_id=user_id, data=data
    )
    return ApiResponse.success(
        data=participant,
        message="Cập nhật trạng thái thành viên thành công",
    )


@router.post(
    "/{meeting_id}/participants/batch-check-in",
    response_model=ApiResponse[list[ParticipantResponse]],
)
@router.post(
    "/{meeting_id}/batch-check-in",
    response_model=ApiResponse[list[ParticipantResponse]],
)
@inject
async def batch_check_in_participants(
    meeting_id: int,
    data: BatchCheckInParticipantsRequest,
    handler: FromDishka[BatchCheckInCommandHandler],
    _current_user: CurrentUser,
    _: Annotated[None, Depends(check_meeting_ownership)],
):
    participants = await handler.execute(
        meeting_id=meeting_id, user_ids=data.user_ids
    )
    return ApiResponse.success(
        data=participants, message="Điểm danh hàng loạt thành công"
    )


__all__ = ["router"]
