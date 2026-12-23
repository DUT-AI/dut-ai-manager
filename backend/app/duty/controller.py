"""Thin FastAPI router for the ``duty`` module (async CQRS + AuthPrincipal)."""

from __future__ import annotations

import json
from datetime import date
from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi import status as http_status

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import DutyPermission
from app.duty.application.commands import (
    ApproveDutyCommandHandler,
    CheckOverdueDutiesCommandHandler,
    CreateDutyCommandHandler,
    DeleteDutyCommandHandler,
    RejectDutyCommandHandler,
    RestoreDutyCommandHandler,
    SubmitDutyEvidenceCommandHandler,
    ToggleDutyScheduleCommandHandler,
    UpdateDutyCommandHandler,
)
from app.duty.application.dtos import (
    DutyCreate,
    DutyResponse,
    DutyUpdate,
    EvidenceUpload,
    RejectDutyRequest,
    SubmitDutyEvidenceCommand,
    ToggleDutyScheduleRequest,
)
from app.duty.application.queries import (
    GetActiveDutiesByMeetingQueryHandler,
    GetDutyByIdQueryHandler,
    GetMyDutiesQueryHandler,
    ListDutiesQueryHandler,
)
from app.duty.contracts import DutyScheduleSummaryDto
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta

router = APIRouter(prefix="/duties", tags=["Duties"])

RequireDutyCreate = Annotated[
    CurrentUser, Depends(PermissionChecker(DutyPermission.CREATE))
]
RequireDutyUpdate = Annotated[
    CurrentUser, Depends(PermissionChecker(DutyPermission.UPDATE))
]
RequireDutyDelete = Annotated[
    CurrentUser, Depends(PermissionChecker(DutyPermission.DELETE))
]


@router.get("", response_model=ApiResponse[list[DutyResponse]])
@inject
async def list_duties(
    handler: FromDishka[ListDutiesQueryHandler],
    _current_user: CurrentUser,
    pagination: Annotated[PaginationParams, Depends()],
    start_date: date | None = None,
    end_date: date | None = None,
    team_id: int | None = None,
    status: str | None = None,
):
    duties, total = await handler.execute(
        start_date=start_date,
        end_date=end_date,
        team_id=team_id,
        status=status,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    meta = PaginationMeta.create(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
    )
    return ApiResponse.success(
        data=duties,
        message="Lấy danh sách trực nhật thành công",
        pagination=meta,
    )


@router.get("/my", response_model=ApiResponse[list[DutyScheduleSummaryDto]])
@inject
async def get_my_duties(
    handler: FromDishka[GetMyDutiesQueryHandler],
    current_user: CurrentUser,
    user_id: int | None = None,
):
    duties = await handler.execute(current_user, user_id=user_id)
    return ApiResponse.success(
        data=duties, message="Lấy lịch trực nhật của tôi thành công"
    )


@router.get(
    "/active-by-meeting/{meeting_id}",
    response_model=ApiResponse[list[DutyScheduleSummaryDto]],
)
@inject
async def get_active_duties_by_meeting(
    meeting_id: int,
    handler: FromDishka[GetActiveDutiesByMeetingQueryHandler],
    _current_user: CurrentUser,
):
    duties = await handler.execute(meeting_id)
    return ApiResponse.success(
        data=duties, message="Lấy lịch trực nhật của buổi họp thành công"
    )


@router.post(
    "", response_model=ApiResponse[DutyResponse], status_code=http_status.HTTP_201_CREATED
)
@inject
async def create_duty(
    body: DutyCreate,
    handler: FromDishka[CreateDutyCommandHandler],
    _current_user: RequireDutyCreate,
):
    duty = await handler.execute(body)
    return ApiResponse.success(
        data=duty,
        message="Tạo ca trực nhật thành công",
        status_code=http_status.HTTP_201_CREATED,
    )


@router.post("/toggle-schedule", response_model=ApiResponse[DutyResponse | None])
@inject
async def toggle_duty_schedule(
    body: ToggleDutyScheduleRequest,
    handler: FromDishka[ToggleDutyScheduleCommandHandler],
    _current_user: RequireDutyCreate,
):
    result = await handler.execute(body)
    action_text = "bật" if body.enabled else "hủy"
    return ApiResponse.success(
        data=result,
        message=f"Đã {action_text} lịch trực nhật thành công",
    )


@router.post("/check-overdue", response_model=ApiResponse[dict[str, int]])
@inject
async def check_overdue_duties(
    handler: FromDishka[CheckOverdueDutiesCommandHandler],
    _current_user: RequireDutyUpdate,
    target_date: date | None = None,
):
    affected = await handler.execute(target_date=target_date)
    return ApiResponse.success(
        data={"processed": affected},
        message="Quét ca trực nhật quá hạn hoàn tất",
    )


@router.get("/{duty_id}", response_model=ApiResponse[DutyResponse])
@inject
async def get_duty_by_id(
    duty_id: int,
    handler: FromDishka[GetDutyByIdQueryHandler],
    _current_user: CurrentUser,
):
    duty = await handler.execute(duty_id)
    return ApiResponse.success(
        data=duty, message="Lấy ca trực nhật thành công"
    )


@router.put("/{duty_id}", response_model=ApiResponse[DutyResponse])
@inject
async def update_duty(
    duty_id: int,
    body: DutyUpdate,
    handler: FromDishka[UpdateDutyCommandHandler],
    _current_user: RequireDutyUpdate,
):
    duty = await handler.execute(duty_id, body)
    return ApiResponse.success(
        data=duty, message="Cập nhật thông tin ca trực nhật thành công"
    )


@router.delete("/{duty_id}", response_model=ApiResponse[None])
@inject
async def delete_duty(
    duty_id: int,
    handler: FromDishka[DeleteDutyCommandHandler],
    _current_user: RequireDutyDelete,
):
    await handler.execute(duty_id)
    return ApiResponse.success(
        data=None, message="Đã xóa ca trực nhật thành công"
    )


@router.post(
    "/{duty_id}/evidence", response_model=ApiResponse[DutyResponse]
)
@router.post("/{duty_id}/submit", response_model=ApiResponse[DutyResponse])
@inject
async def submit_duty_evidence(
    duty_id: int,
    handler: FromDishka[SubmitDutyEvidenceCommandHandler],
    current_user: CurrentUser,
    files: list[UploadFile] = File(...),
    checklist: str | None = Form(None),
    custom_checklist: str | None = Form(None),
    note: str | None = Form(None),
):
    raw_checklist = checklist or custom_checklist
    parsed_checklist = None
    if raw_checklist:
        try:
            parsed_checklist = json.loads(raw_checklist)
        except (TypeError, ValueError):
            parsed_checklist = None

    uploads: list[EvidenceUpload] = []
    for upload in files:
        if not upload.filename:
            continue
        uploads.append(
            EvidenceUpload(
                filename=upload.filename,
                content=await upload.read(),
                content_type=upload.content_type or "image/jpeg",
            )
        )

    command = SubmitDutyEvidenceCommand(
        evidence=uploads,
        checklist=parsed_checklist,
        note=note,
    )
    result = await handler.execute(duty_id, command, current_user)
    return ApiResponse.success(
        data=result,
        message="Nộp minh chứng trực nhật thành công, đang chờ Admin/HR duyệt",
    )


@router.post("/{duty_id}/approve", response_model=ApiResponse[DutyResponse])
@inject
async def approve_duty(
    duty_id: int,
    handler: FromDishka[ApproveDutyCommandHandler],
    current_user: RequireDutyUpdate,
):
    result = await handler.execute(duty_id, current_user)
    return ApiResponse.success(
        data=result, message="Đã duyệt ca trực nhật thành công"
    )


@router.post("/{duty_id}/reject", response_model=ApiResponse[DutyResponse])
@inject
async def reject_duty(
    duty_id: int,
    body: RejectDutyRequest,
    handler: FromDishka[RejectDutyCommandHandler],
    current_user: RequireDutyUpdate,
):
    result = await handler.execute(duty_id, body.reason, current_user)
    return ApiResponse.success(
        data=result, message="Đã từ chối minh chứng ca trực nhật"
    )


@router.post("/{duty_id}/restore", response_model=ApiResponse[DutyResponse])
@inject
async def restore_duty(
    duty_id: int,
    handler: FromDishka[RestoreDutyCommandHandler],
    _current_user: RequireDutyUpdate,
):
    result = await handler.execute(duty_id)
    return ApiResponse.success(
        data=result, message="Hồi phục ca trực nhật thành công"
    )


__all__ = ["router"]
