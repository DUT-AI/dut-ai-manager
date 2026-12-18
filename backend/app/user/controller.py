"""Thin FastAPI router for the ``user`` module."""

from __future__ import annotations

from io import BytesIO
from typing import Annotated

import pandas as pd
from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends, Query, Response, UploadFile

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import UserPermission
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta
from app.user.application.commands import (
    CreateUserCommandHandler,
    DeactivateUserCommandHandler,
    ImportUsersCommandHandler,
    UpdateAvatarCommandHandler,
    UpdateMeCommandHandler,
    UpdateUserCommandHandler,
)
from app.user.application.dtos import (
    UserCreate,
    UserImportResult,
    UserOptionDto,
    UserResponseDto,
    UserSettingsUpdate,
    UserStatus,
    UserUpdate,
)
from app.user.application.queries import (
    GetUserByIdQueryHandler,
    ListUserOptionsQueryHandler,
    ListUsersQueryHandler,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=ApiResponse[list[UserResponseDto]])
@inject
async def list_users(
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.READ))],
    handler: FromDishka[ListUsersQueryHandler],
    pagination: Annotated[PaginationParams, Depends()],
    keyword: str | None = Query(None, description="Search by name or email"),
    role: str | None = Query(None, description="Filter by role name"),
    status: UserStatus | None = Query(None, description="Filter by user status"),
):
    users, total = await handler.execute(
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
        data=users,
        message="Fetched users successfully",
        pagination=meta,
    )


@router.get("/options", response_model=ApiResponse[list[UserOptionDto]])
@inject
async def get_user_options(
    _: CurrentUser,
    handler: FromDishka[ListUserOptionsQueryHandler],
):
    users = await handler.execute()
    return ApiResponse.success(
        data=users,
        message="Fetched user options successfully",
    )


@router.get("/template")
async def download_user_import_template(
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.CREATE))],
):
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
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers=headers,
    )


@router.put("/me", response_model=ApiResponse[UserResponseDto])
@inject
async def update_me(
    settings_data: UserSettingsUpdate,
    current_user: CurrentUser,
    handler: FromDishka[UpdateMeCommandHandler],
):
    updated = await handler.execute(current_user.user_id, settings_data)
    return ApiResponse.success(
        data=updated,
        message="Settings updated successfully",
        status_code=200,
    )


@router.post("/me/avatar", response_model=ApiResponse[UserResponseDto])
@inject
async def update_avatar(
    file: UploadFile,
    current_user: CurrentUser,
    handler: FromDishka[UpdateAvatarCommandHandler],
):
    content = await file.read()
    updated = await handler.execute(
        current_user.user_id,
        file_data=content,
        filename=file.filename,
        content_type=file.content_type,
    )
    return ApiResponse.success(
        data=updated, message="Avatar updated successfully"
    )


@router.get("/{user_id}", response_model=ApiResponse[UserResponseDto])
@inject
async def get_user_by_id(
    user_id: int,
    handler: FromDishka[GetUserByIdQueryHandler],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.READ))],
):
    user = await handler.execute(user_id)
    return ApiResponse.success(
        data=user, message="Fetched user profile"
    )


@router.post("", response_model=ApiResponse[UserResponseDto])
@inject
async def create_user(
    user_data: UserCreate,
    handler: FromDishka[CreateUserCommandHandler],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.CREATE))],
):
    user = await handler.execute(user_data)
    return ApiResponse.success(
        data=user, message="User created successfully"
    )


@router.post("/import", response_model=ApiResponse[UserImportResult])
@inject
async def import_users(
    file: UploadFile,
    handler: FromDishka[ImportUsersCommandHandler],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.CREATE))],
):
    content = await file.read()
    result = await handler.execute(filename=file.filename, content=content)
    return ApiResponse.success(data=result, message="User import completed")


@router.put("/{user_id}", response_model=ApiResponse[UserResponseDto])
@inject
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    handler: FromDishka[UpdateUserCommandHandler],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.UPDATE))],
):
    updated = await handler.execute(user_id, user_data)
    return ApiResponse.success(
        data=updated, message="User updated successfully"
    )


@router.delete("/{user_id}", response_model=ApiResponse[bool])
@inject
async def delete_user(
    user_id: int,
    handler: FromDishka[DeactivateUserCommandHandler],
    _: Annotated[CurrentUser, Depends(PermissionChecker(UserPermission.DELETE))],
):
    success = await handler.execute(user_id)
    return ApiResponse.success(data=success, message="User deleted successfully")
