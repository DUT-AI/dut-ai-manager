"""Thin FastAPI router for homework CRUD, submissions, reports and sync."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, Query, status

from app.core.deps import CurrentUser, PermissionChecker, requireManageApiKey
from app.core.permissions import HomeworkPermission
from app.homework.application.commands import (
    BackfillHomeworkExercisesCommandHandler,
    CreateHomeworkCommandHandler,
    DeleteHomeworkCommandHandler,
    RecordHomeworkSubmissionCommandHandler,
    RescanAllHomeworksCommandHandler,
    SyncHomeworkFromQuizCommandHandler,
    SyncMyUnsubmittedHomeworksCommandHandler,
    UpdateHomeworkCommandHandler,
)
from app.homework.application.dtos import (
    BackfillHomeworkExercisesResult,
    HomeworkCreate,
    HomeworkReportResponse,
    HomeworkResponse,
    HomeworkResponseDetail,
    HomeworkSubmissionDetailResponse,
    HomeworkSubmissionStatusResponse,
    HomeworkSubmissionWebhookIn,
    HomeworkUpdate,
    HomeworkWebhookResponse,
    MyHomeworkDetailResponse,
    MyHomeworksPageResponse,
    SyncHomeworkResult,
    SyncMyHomeworksResult,
)
from app.homework.application.queries import (
    GetHomeworkDetailQueryHandler,
    GetHomeworksPagedQueryHandler,
    GetHomeworkSubmissionStatusQueryHandler,
    GetMyHomeworkDetailQueryHandler,
    GetUnsubmittedHomeworkReportQueryHandler,
    GetUnsubmittedHomeworksForUserQueryHandler,
    GetUserHomeworksQueryHandler,
    GetUserHomeworkSubmissionsQueryHandler,
)
from app.homework.domain.ports import HomeworkAssigneeRepositoryPort
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta
from app.shared.domain.exceptions import EntityNotFoundError

router = APIRouter(prefix="/homeworks", tags=["homeworks"])

RequireHomeworkRead = Annotated[
    CurrentUser, Depends(PermissionChecker(HomeworkPermission.READ))
]
RequireHomeworkCreate = Annotated[
    CurrentUser, Depends(PermissionChecker(HomeworkPermission.CREATE))
]
RequireHomeworkUpdate = Annotated[
    CurrentUser, Depends(PermissionChecker(HomeworkPermission.UPDATE))
]
RequireHomeworkDelete = Annotated[
    CurrentUser, Depends(PermissionChecker(HomeworkPermission.DELETE))
]


@router.get("", response_model=ApiResponse[list[HomeworkResponse]])
@inject
async def get_all_homeworks(
    handler: FromDishka[GetHomeworksPagedQueryHandler],
    _: RequireHomeworkRead,
    pagination: Annotated[PaginationParams, Depends()],
    deleted: bool = False,
):
    homeworks, total = await handler.execute(
        page=pagination.page, page_size=pagination.page_size, deleted=deleted
    )
    meta = PaginationMeta.create(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
    )
    return ApiResponse.success(
        data=homeworks,
        message="Homeworks retrieved successfully",
        pagination=meta,
    )


@router.post("/admin/rescan-all", response_model=ApiResponse[dict[str, Any]])
@router.post("/rescan-all", response_model=ApiResponse[dict[str, Any]])
@inject
async def rescan_all_homeworks(
    handler: FromDishka[RescanAllHomeworksCommandHandler],
    _: RequireHomeworkCreate,
    dry_run: bool = Query(False, description="Chạy thử nghiệm không lưu DB"),
):
    count = 0 if dry_run else await handler.execute()
    return ApiResponse.success(
        data={
            "message": "Rescan completed",
            "violations_processed": count,
            "dry_run": dry_run,
        }
    )


@router.post(
    "/admin/backfill-exercises",
    response_model=ApiResponse[BackfillHomeworkExercisesResult],
)
@router.post(
    "/backfill-exercises",
    response_model=ApiResponse[BackfillHomeworkExercisesResult],
)
@inject
async def backfill_homework_exercises(
    handler: FromDishka[BackfillHomeworkExercisesCommandHandler],
    _: RequireHomeworkCreate,
    sync_submissions: bool = Query(
        True, description="Đồng bộ kèm toàn bộ lượt nộp từ Quiz API"
    ),
):
    result = await handler.execute(sync_submissions=sync_submissions)
    return ApiResponse.success(
        data=result,
        message="Hoàn tất chuẩn hóa danh mục bài tập con.",
    )


@router.get("/me", response_model=ApiResponse[MyHomeworksPageResponse])
@inject
async def get_my_homeworks(
    current_user: CurrentUser,
    handler: FromDishka[GetUserHomeworksQueryHandler],
    _: RequireHomeworkRead,
    pagination: Annotated[PaginationParams, Depends()],
    status: Literal["all", "uncompleted", "completed", "overdue"] = Query(
        "all", description="Lọc theo trạng thái hoàn thành / quá hạn"
    ),
    search: str | None = Query(None, description="Tìm kiếm theo tên bài tập"),
):
    result, total = await handler.execute(
        current_user.user_id,
        page=pagination.page,
        page_size=pagination.page_size,
        status=status,
        search=search,
    )
    meta = PaginationMeta.create(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
    )
    return ApiResponse.success(data=result, pagination=meta)


@router.get(
    "/me/unsubmitted",
    response_model=ApiResponse[list[HomeworkResponse]],
)
@inject
async def get_my_unsubmitted_homeworks(
    current_user: CurrentUser,
    handler: FromDishka[GetUnsubmittedHomeworksForUserQueryHandler],
    _: RequireHomeworkRead,
):
    result = await handler.execute(current_user.user_id)
    return ApiResponse.success(data=result)


@router.post("/me/sync", response_model=ApiResponse[SyncMyHomeworksResult])
@router.post(
    "/me/sync-unsubmitted", response_model=ApiResponse[SyncMyHomeworksResult]
)
@inject
async def sync_my_unsubmitted_homeworks(
    current_user: CurrentUser,
    handler: FromDishka[SyncMyUnsubmittedHomeworksCommandHandler],
    _: RequireHomeworkRead,
):
    result = await handler.execute(current_user.user_id)
    message = (
        f"Đã đồng bộ {result.synced_count}/{result.total_checked} bài tập chưa hoàn thành từ Quiz."
        if result.total_checked > 0
        else "Tất cả bài tập của bạn đã được hoàn thành."
    )
    return ApiResponse.success(data=result, message=message)


@router.get(
    "/me/{homework_id}", response_model=ApiResponse[MyHomeworkDetailResponse]
)
@inject
async def get_my_homework_detail(
    homework_id: int,
    current_user: CurrentUser,
    handler: FromDishka[GetMyHomeworkDetailQueryHandler],
    _: RequireHomeworkRead,
):
    result = await handler.execute(homework_id, current_user.user_id)
    if result is None:
        raise EntityNotFoundError(
            "Homework not found", details={"homework_id": homework_id}
        )
    return ApiResponse.success(data=result)


@router.post(
    "", response_model=ApiResponse[HomeworkResponse], status_code=status.HTTP_201_CREATED
)
@inject
async def create_homework(
    data: HomeworkCreate,
    handler: FromDishka[CreateHomeworkCommandHandler],
    _: RequireHomeworkCreate,
):
    result = await handler.execute(data)
    return ApiResponse.success(
        data=result,
        message="Homework created successfully",
        status_code=status.HTTP_201_CREATED,
    )


@router.get(
    "/report/unsubmitted", response_model=ApiResponse[list[HomeworkReportResponse]]
)
@router.get(
    "/reports/unsubmitted", response_model=ApiResponse[list[HomeworkReportResponse]]
)
@inject
async def get_unsubmitted_report(
    handler: FromDishka[GetUnsubmittedHomeworkReportQueryHandler],
    _: RequireHomeworkRead,
):
    result = await handler.execute()
    return ApiResponse.success(data=result)


@router.get(
    "/report/unsubmitted/{user_id}",
    response_model=ApiResponse[list[HomeworkResponse]],
)
@inject
async def get_unsubmitted_by_user(
    user_id: int,
    handler: FromDishka[GetUnsubmittedHomeworksForUserQueryHandler],
    _: RequireHomeworkRead,
):
    result = await handler.execute(user_id)
    return ApiResponse.success(data=result)


@router.get(
    "/users/{user_id}/submissions",
    response_model=ApiResponse[HomeworkSubmissionStatusResponse],
)
@router.get(
    "/{homework_id}/submission-status",
    response_model=ApiResponse[HomeworkSubmissionStatusResponse],
)
@inject
async def get_homework_submission_status(
    handler: FromDishka[GetHomeworkSubmissionStatusQueryHandler],
    _: RequireHomeworkRead,
    homework_id: int | None = None,
    user_id: int | None = None,
):
    target_hw_id = homework_id if homework_id is not None else user_id
    if target_hw_id is None:
        raise EntityNotFoundError("Homework not found")
    result = await handler.execute(target_hw_id)
    if result is None:
        raise EntityNotFoundError(
            "Homework not found", details={"homework_id": target_hw_id}
        )
    return ApiResponse.success(data=result)


@router.get("/{homework_id}", response_model=ApiResponse[HomeworkResponseDetail])
@inject
async def get_homework(
    homework_id: int,
    handler: FromDishka[GetHomeworkDetailQueryHandler],
    _: RequireHomeworkRead,
):
    result = await handler.execute(homework_id)
    if result is None:
        raise EntityNotFoundError(
            "Homework not found", details={"homework_id": homework_id}
        )
    return ApiResponse.success(data=result)


@router.put("/{homework_id}", response_model=ApiResponse[HomeworkResponse])
@inject
async def update_homework(
    homework_id: int,
    data: HomeworkUpdate,
    handler: FromDishka[UpdateHomeworkCommandHandler],
    assignee_repo: FromDishka[HomeworkAssigneeRepositoryPort],
    _: RequireHomeworkUpdate,
):
    result = await handler.execute(homework_id, data)
    effective_dl = data.deadline
    if effective_dl is None and result.id:
        min_deadlines = await assignee_repo.get_min_deadlines_by_homework_ids(
            [result.id]
        )
        effective_dl = min_deadlines.get(result.id)
    if effective_dl != result.deadline:
        result = result.model_copy(update={"deadline": effective_dl})
    return ApiResponse.success(data=result)


@router.delete("/{homework_id}", response_model=ApiResponse[bool])
@inject
async def delete_homework(
    homework_id: int,
    handler: FromDishka[DeleteHomeworkCommandHandler],
    _: RequireHomeworkDelete,
):
    result = await handler.execute(homework_id)
    return ApiResponse.success(data=result)


@router.post(
    "/webhook/submission",
    response_model=ApiResponse[HomeworkWebhookResponse],
    dependencies=[requireManageApiKey()],
)
@inject
async def receive_submission_webhook(
    payload: HomeworkSubmissionWebhookIn,
    handler: FromDishka[RecordHomeworkSubmissionCommandHandler],
):
    res = await handler.execute(payload)
    return ApiResponse.success(data=res)


@router.post(
    "/{homework_id}/submissions",
    response_model=ApiResponse[HomeworkWebhookResponse],
)
@inject
async def receive_homework_submission(
    homework_id: int,
    payload: HomeworkSubmissionWebhookIn,
    handler: FromDishka[RecordHomeworkSubmissionCommandHandler],
    _: RequireHomeworkRead,
):
    res = await handler.execute(payload, homework_id=homework_id)
    return ApiResponse.success(data=res)


@router.get(
    "/{homework_id}/users/{user_id}/submissions",
    response_model=ApiResponse[list[HomeworkSubmissionDetailResponse]],
)
@inject
async def get_user_homework_submissions(
    homework_id: int,
    user_id: int,
    handler: FromDishka[GetUserHomeworkSubmissionsQueryHandler],
    _: RequireHomeworkRead,
):
    submissions = await handler.execute(homework_id, user_id)
    return ApiResponse.success(data=submissions)


@router.post(
    "/{homework_id}/sync", response_model=ApiResponse[SyncHomeworkResult]
)
@inject
async def sync_homework_from_quiz(
    homework_id: int,
    handler: FromDishka[SyncHomeworkFromQuizCommandHandler],
    _: RequireHomeworkRead,
):
    result = await handler.execute(homework_id)
    return ApiResponse.success(data=result)


__all__ = ["router"]
