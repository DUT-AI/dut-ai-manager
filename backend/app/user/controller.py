"""
User Web Controller — provides API routes.
"""

from io import BytesIO
from typing import Annotated

import pandas as pd
from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response, UploadFile

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import UserPermission
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta
from app.user.application import (
    CreateUserUseCase,
    DeleteUserUseCase,
    GetUserUseCase,
    ImportUsersUseCase,
    UpdateAvatarUseCase,
    UpdateUserUseCase,
)
from app.user.application.dtos import (
    UserCreate,
    UserImportResult,
    UserOptionDto,
    UserResponse,
    UserSettingsUpdate,
    UserStatus,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=ApiResponse[list[UserResponse]])
@inject
async def list_users(
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.READ))],
    uc: FromDishka[GetUserUseCase],
    pagination: Annotated[PaginationParams, Depends()],
    keyword: str | None = Query(None, description="Search by name or email"),
    role: str | None = Query(None, description="Filter by role name"),
    status: UserStatus | None = Query(None, description="Filter by user status"),
):
    """List users with server-side pagination, search, role and status filtering."""
    users, total = uc.get_paged(
        page=pagination.page,
        page_size=pagination.page_size,
        keyword=keyword,
        role=role,
        status=status,
    )
    meta = PaginationMeta.create(
        page=pagination.page,
        page_size=pagination.page_size,
        total=total,
    )
    return ApiResponse.success(
        data=[UserResponse.model_validate(u) for u in users],
        message="Fetched users successfully",
        pagination=meta,
    )


@router.get("/options", response_model=ApiResponse[list[UserOptionDto]])
@inject
async def get_user_options(
    _: CurrentUser,
    uc: FromDishka[GetUserUseCase],
):
    """Get lightweight list of active users for dropdowns."""
    users = uc.get_active_users()
    return ApiResponse.success(
        data=[
            UserOptionDto(id=u.id, name=u.name, email=u.email, avatar_url=u.avatar_url)
            for u in users
        ],
        message="Fetched user options successfully",
    )


@router.get("/template")
async def download_user_import_template(
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.CREATE))],
):
    """Download template Excel file for bulk importing users."""
    df = pd.DataFrame(
        [
            {
                "name": "Nguyễn Văn A",
                "email": "nguyenvana@gmail.com",
                "phone_number": "0901234567",
            },
            {
                "name": "Trần Thị B",
                "email": "tranthib@gmail.com",
                "phone_number": "0987654321",
            },
        ]
    )
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Users")
    output.seek(0)

    headers = {
        "Content-Disposition": 'attachment; filename="user_import_template.xlsx"'
    }
    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.get("/{user_id}", response_model=ApiResponse[UserResponse])
@inject
async def get_user_by_id(
    user_id: int,
    uc: FromDishka[GetUserUseCase],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.READ))],
):
    """Retrieve a specific user by ID."""
    user = uc.execute(user_id)
    return ApiResponse.success(
        data=UserResponse.model_validate(user), message="Fetched user profile"
    )


@router.post(
    "",
    response_model=ApiResponse[UserResponse],
)
@inject
async def create_user(
    user_data: UserCreate,
    background_tasks: BackgroundTasks,
    uc: FromDishka[CreateUserUseCase],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.CREATE))],
):
    """Create a new user (and auth account)."""
    user = await uc.execute(user_data, background_tasks)
    return ApiResponse.success(
        data=UserResponse.model_validate(user), message="User created successfully"
    )


@router.post("/import", response_model=ApiResponse[UserImportResult])
@inject
async def import_users(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    uc: FromDishka[ImportUsersUseCase],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.CREATE))],
):
    """Bulk import users from file."""
    result = await uc.execute(file, background_tasks)
    return ApiResponse.success(data=result, message="User import completed")


@router.post("/me/avatar", response_model=ApiResponse[UserResponse])
@inject
async def update_avatar(
    file: UploadFile,
    uc: FromDishka[UpdateAvatarUseCase],
    current_user: CurrentUser,
):
    """Upload and set user avatar."""
    assert current_user.id is not None
    user = await uc.execute(current_user.id, file)
    return ApiResponse.success(
        data=UserResponse.model_validate(user), message="Avatar updated successfully"
    )


@router.put("/{user_id}", response_model=ApiResponse[UserResponse])
@inject
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    uc: FromDishka[UpdateUserUseCase],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.UPDATE))],
):
    """Update user information."""
    updated = uc.execute(user_id, **user_data.model_dump(exclude_unset=True))
    return ApiResponse.success(
        data=UserResponse.model_validate(updated), message="User updated successfully"
    )


@router.delete("/{user_id}", response_model=ApiResponse[bool])
@inject
async def delete_user(
    user_id: int,
    uc: FromDishka[DeleteUserUseCase],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.DELETE))],
):
    """Delete a user account."""
    success = uc.execute(user_id)
    return ApiResponse.success(data=success, message="User deleted successfully")


@router.put(
    "/me/settings",
    response_model=ApiResponse[UserResponse],
)
@inject
async def update_me(
    settings_data: UserSettingsUpdate,
    current_user: CurrentUser,
    uc: FromDishka[UpdateUserUseCase],
):
    """Cập nhật cài đặt cá nhân (avatar_url, discord_id, check_in_card_code, timezone)."""
    assert current_user.id is not None
    updated = uc.execute(
        current_user.id, **settings_data.model_dump(exclude_unset=True)
    )
    return ApiResponse.success(
        data=UserResponse.model_validate(updated),
        message="Settings updated successfully",
        status_code=200,
    )
