"""Thin FastAPI router for meeting evaluation endpoints."""

from __future__ import annotations

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, status

from app.core.deps import CurrentUser
from app.meeting.application.commands import (
    SubmitMeetingOverallEvaluationCommandHandler,
    SubmitTraineeEvaluationCommandHandler,
)
from app.meeting.application.queries import (
    GetMeetingEvaluationSummaryQueryHandler,
    GetMeetingOverallEvaluationQueryHandler,
    GetMyEvaluationResultQueryHandler,
    GetMySubmittedEvaluationQueryHandler,
)
from app.meeting.domain.policy import MeetingAuthorizationPolicy
from app.meeting.schemas import (
    EvaluationResponse,
    MeetingEvaluationSummaryResponse,
    MeetingOverallEvaluationResponse,
    SubmitMeetingOverallEvaluationRequest,
    TraineeSubmitEvaluationRequest,
)
from app.shared.application.response import ApiResponse
from app.shared.domain.exceptions import ForbiddenError, ValidationDomainError

router = APIRouter(prefix="/meetings", tags=["Meetings"])


@router.post(
    "/{meeting_id}/evaluations/overall",
    response_model=ApiResponse[MeetingOverallEvaluationResponse],
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/{meeting_id}/overall-evaluation",
    response_model=ApiResponse[MeetingOverallEvaluationResponse],
    status_code=status.HTTP_201_CREATED,
)
@inject
async def submit_meeting_overall_evaluation(
    meeting_id: int,
    data: SubmitMeetingOverallEvaluationRequest,
    handler: FromDishka[SubmitMeetingOverallEvaluationCommandHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(
        meeting_id=meeting_id,
        trainer_id=current_user.user_id,
        data=data,
    )
    return ApiResponse.success(
        data=result,
        message="Đánh giá tổng thể buổi học thành công",
        status_code=status.HTTP_201_CREATED,
    )


@router.get(
    "/{meeting_id}/evaluations/overall",
    response_model=ApiResponse[MeetingOverallEvaluationResponse | None],
)
@router.get(
    "/{meeting_id}/overall-evaluation",
    response_model=ApiResponse[MeetingOverallEvaluationResponse | None],
)
@inject
async def get_meeting_overall_evaluation(
    meeting_id: int,
    handler: FromDishka[GetMeetingOverallEvaluationQueryHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(meeting_id=meeting_id, actor=current_user)
    return ApiResponse.success(data=result)


@router.post(
    "/{meeting_id}/evaluations/trainer",
    response_model=ApiResponse[EvaluationResponse],
    status_code=status.HTTP_400_BAD_REQUEST,
    deprecated=True,
)
@inject
async def submit_trainer_evaluation(
    meeting_id: int,
    _current_user: CurrentUser,
    _data: dict | None = None,
):
    raise ValidationDomainError(
        "Tính năng Giảng viên đánh giá từng cá nhân đã được loại bỏ. "
        "Vui lòng sử dụng Đánh giá tổng thể buổi học."
    )


@router.post(
    "/{meeting_id}/evaluations/trainee",
    response_model=ApiResponse[EvaluationResponse],
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/{meeting_id}/evaluations",
    response_model=ApiResponse[EvaluationResponse],
    status_code=status.HTTP_201_CREATED,
)
@inject
async def submit_trainee_evaluation(
    meeting_id: int,
    data: TraineeSubmitEvaluationRequest,
    handler: FromDishka[SubmitTraineeEvaluationCommandHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(
        meeting_id=meeting_id,
        reviewer_id=current_user.user_id,
        data=data,
    )
    return ApiResponse.success(
        data=result,
        message="Gửi đánh giá Trainer thành công",
        status_code=status.HTTP_201_CREATED,
    )


@router.get(
    "/{meeting_id}/evaluations/summary",
    response_model=ApiResponse[MeetingEvaluationSummaryResponse],
)
@inject
async def get_meeting_evaluation_summary(
    meeting_id: int,
    handler: FromDishka[GetMeetingEvaluationSummaryQueryHandler],
    current_user: CurrentUser,
):
    if not MeetingAuthorizationPolicy.can_view_evaluation_summary(current_user):
        raise ForbiddenError(
            "Chỉ Quản trị viên mới có quyền xem báo cáo tổng hợp đánh giá"
        )
    summary = await handler.execute(
        meeting_id=meeting_id, current_user_id=current_user.user_id
    )
    return ApiResponse.success(data=summary)


@router.get(
    "/{meeting_id}/evaluations/my-submission",
    response_model=ApiResponse[EvaluationResponse | None],
)
@inject
async def get_my_submitted_evaluation(
    meeting_id: int,
    handler: FromDishka[GetMySubmittedEvaluationQueryHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(
        meeting_id=meeting_id, current_user_id=current_user.user_id
    )
    return ApiResponse.success(data=result)


@router.get(
    "/{meeting_id}/evaluations/my-result",
    response_model=ApiResponse[EvaluationResponse | None],
)
@router.get(
    "/{meeting_id}/evaluations/me",
    response_model=ApiResponse[EvaluationResponse | None],
)
@inject
async def get_my_evaluation_result(
    meeting_id: int,
    handler: FromDishka[GetMyEvaluationResultQueryHandler],
    current_user: CurrentUser,
):
    result = await handler.execute(
        meeting_id=meeting_id, current_user_id=current_user.user_id
    )
    return ApiResponse.success(data=result)


__all__ = ["router"]
