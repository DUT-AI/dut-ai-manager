"""Thin FastAPI router for homework CRUD, submissions, reports and sync."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, Query, status

from app.core.deps import (
    CurrentUser,
    PermissionChecker,
    require_any_permission,
    requireManageApiKey,
)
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
    QuizLessonCatalogDto,
    QuizLessonListResponse,
    SyncHomeworkResult,
    SyncMyHomeworksResult,
)
from app.homework.application.queries import (
    GetHomeworkDetailQueryHandler,
    GetHomeworksPagedQueryHandler,
    GetHomeworkSubmissionStatusQueryHandler,
    GetMyHomeworkDetailQueryHandler,
    GetQuizLessonCatalogQueryHandler,
    GetUnsubmittedHomeworkReportQueryHandler,
    GetUnsubmittedHomeworksForUserQueryHandler,
    GetUserHomeworksQueryHandler,
    GetUserHomeworkSubmissionsQueryHandler,
    SearchQuizLessonsQueryHandler,
)
from app.homework.domain.ports import HomeworkAssigneeRepositoryPort
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta
from app.shared.domain.exceptions import EntityNotFoundError, ForbiddenError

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
RequireHomeworkManage = Annotated[
    CurrentUser, Depends(PermissionChecker(HomeworkPermission.MANAGE))
]
RequireHomeworkCreateOrUpdate = Annotated[
    CurrentUser,
    require_any_permission(
        HomeworkPermission.CREATE,
        HomeworkPermission.UPDATE,
        HomeworkPermission.MANAGE,
    ),
]


def _ensure_manage_or_self(current_user: CurrentUser, target_user_id: int) -> None:
    if (
        not current_user.has_permission(HomeworkPermission.MANAGE.value)
        and current_user.user_id != target_user_id
    ):
        raise ForbiddenError(
            "Bạn không có quyền xem dữ liệu bài tập của thành viên khác."
        )


@router.get("/quiz/lessons", response_model=ApiResponse[QuizLessonListResponse])
@inject
async def search_quiz_lessons(
    handler: FromDishka[SearchQuizLessonsQueryHandler],
    _: RequireHomeworkCreateOrUpdate,
    search: str | None = Query(None, description="Tìm kiếm bài học theo tên hoặc slug"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    result = await handler.execute(search=search, page=page, page_size=page_size)
    return ApiResponse.success(data=result)


@router.get(
    "/quiz/lessons/{slug}/catalog",
    response_model=ApiResponse[QuizLessonCatalogDto],
)
@inject
async def get_quiz_lesson_catalog(
    slug: str,
    handler: FromDishka[GetQuizLessonCatalogQueryHandler],
    _: RequireHomeworkCreateOrUpdate,
):
    result = await handler.execute(slug)
    return ApiResponse.success(data=result)


@router.get("", response_model=ApiResponse[list[HomeworkResponse]])
@inject
async def get_all_homeworks(
    handler: FromDishka[GetHomeworksPagedQueryHandler],
    _: RequireHomeworkManage,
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
    _: RequireHomeworkManage,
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
    _: RequireHomeworkManage,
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
    _: RequireHomeworkManage,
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
    current_user: CurrentUser,
    handler: FromDishka[GetUnsubmittedHomeworksForUserQueryHandler],
    _: RequireHomeworkRead,
):
    _ensure_manage_or_self(current_user, user_id)
    result = await handler.execute(user_id)
    return ApiResponse.success(data=result)


@router.get(
    "/{homework_id}/submission-status",
    response_model=ApiResponse[HomeworkSubmissionStatusResponse],
)
@inject
async def get_homework_submission_status(
    homework_id: int,
    handler: FromDishka[GetHomeworkSubmissionStatusQueryHandler],
    _: RequireHomeworkManage,
):
    result = await handler.execute(homework_id)
    if result is None:
        raise EntityNotFoundError(
            "Homework not found", details={"homework_id": homework_id}
        )
    return ApiResponse.success(data=result)


@router.get("/{homework_id}", response_model=ApiResponse[HomeworkResponseDetail])
@inject
async def get_homework(
    homework_id: int,
    handler: FromDishka[GetHomeworkDetailQueryHandler],
    _: RequireHomeworkManage,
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
    _: RequireHomeworkUpdate,
):
    result = await handler.execute(homework_id, data)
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


@router.get(
    "/{homework_id}/users/{user_id}/submissions",
    response_model=ApiResponse[list[HomeworkSubmissionDetailResponse]],
)
@inject
async def get_user_homework_submissions(
    homework_id: int,
    user_id: int,
    current_user: CurrentUser,
    handler: FromDishka[GetUserHomeworkSubmissionsQueryHandler],
    _: RequireHomeworkRead,
):
    _ensure_manage_or_self(current_user, user_id)
    submissions = await handler.execute(homework_id, user_id)
    return ApiResponse.success(data=submissions)


@router.post(
    "/{homework_id}/sync", response_model=ApiResponse[SyncHomeworkResult]
)
@inject
async def sync_homework_from_quiz(
    homework_id: int,
    current_user: CurrentUser,
    handler: FromDishka[SyncHomeworkFromQuizCommandHandler],
    assignee_repo: FromDishka[HomeworkAssigneeRepositoryPort],
    _: RequireHomeworkRead,
):
    if not current_user.has_permission(HomeworkPermission.MANAGE.value):
        assignee = await assignee_repo.get_assignee(homework_id, current_user.user_id)
        if assignee is None:
            raise ForbiddenError(
                "Bạn không được giao bài tập này để thực hiện đồng bộ."
            )
    result = await handler.execute(homework_id)
    return ApiResponse.success(data=result)


__all__ = ["router"]
