"""Thin FastAPI router for the ``rbac`` module."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import RolePermission
from app.rbac.application.commands import (
    AssignPermissionToRoleCommandHandler,
    CreatePermissionCommandHandler,
    CreateRoleApiKeyCommandHandler,
    CreateRoleCommandHandler,
    DeletePermissionCommandHandler,
    DeleteRoleCommandHandler,
    RemovePermissionFromRoleCommandHandler,
    RevokeRoleApiKeyCommandHandler,
    SetUserRolesCommandHandler,
    UpdatePermissionCommandHandler,
    UpdateRoleCommandHandler,
)
from app.rbac.application.dtos import (
    PermissionCreate,
    PermissionResponse,
    PermissionUpdate,
    RoleApiKeyCreate,
    RoleApiKeyResponse,
    RoleApiKeySecret,
    RoleCreate,
    RoleResponse,
    RoleUpdate,
    UserRolesResponse,
    UserRolesUpdate,
)
from app.rbac.application.queries import (
    GetRoleByIdQueryHandler,
    GetUserRolesQueryHandler,
    ListPermissionsQueryHandler,
    ListRoleApiKeysQueryHandler,
    ListRolesQueryHandler,
)
from app.shared.application.response import ApiResponse

router = APIRouter(prefix="/rbac", tags=["rbac"])

RequireRoleRead = Annotated[CurrentUser, Depends(PermissionChecker(RolePermission.READ))]
RequireRoleCreate = Annotated[CurrentUser, Depends(PermissionChecker(RolePermission.CREATE))]
RequireRoleUpdate = Annotated[CurrentUser, Depends(PermissionChecker(RolePermission.UPDATE))]
RequireRoleDelete = Annotated[CurrentUser, Depends(PermissionChecker(RolePermission.DELETE))]


@router.get("/roles", response_model=ApiResponse[list[RoleResponse]])
@inject
async def list_roles(
    handler: FromDishka[ListRolesQueryHandler],
    _: RequireRoleRead,
):
    roles = await handler.execute()
    return ApiResponse.success(data=roles, message="Roles retrieved successfully")


@router.get("/roles/{role_id}", response_model=ApiResponse[RoleResponse])
@inject
async def get_role_by_id(
    role_id: int,
    handler: FromDishka[GetRoleByIdQueryHandler],
    _: RequireRoleRead,
):
    role = await handler.execute(role_id)
    return ApiResponse.success(data=role, message="Role retrieved successfully")


@router.post("/roles", response_model=ApiResponse[RoleResponse])
@inject
async def create_role(
    data: RoleCreate,
    handler: FromDishka[CreateRoleCommandHandler],
    _: RequireRoleCreate,
):
    role = await handler.execute(data)
    return ApiResponse.created(data=role, message="Role created successfully")


@router.put("/roles/{role_id}", response_model=ApiResponse[RoleResponse])
@inject
async def update_role(
    role_id: int,
    data: RoleUpdate,
    handler: FromDishka[UpdateRoleCommandHandler],
    _: RequireRoleUpdate,
):
    role = await handler.execute(role_id, data)
    return ApiResponse.success(data=role, message="Role updated successfully")


@router.delete("/roles/{role_id}", response_model=ApiResponse[bool])
@inject
async def delete_role(
    role_id: int,
    handler: FromDishka[DeleteRoleCommandHandler],
    _: RequireRoleDelete,
):
    deleted = await handler.execute(role_id)
    return ApiResponse.success(data=deleted, message="Role deleted successfully")


@router.get("/permissions", response_model=ApiResponse[list[PermissionResponse]])
@inject
async def list_permissions(
    handler: FromDishka[ListPermissionsQueryHandler],
    _: RequireRoleRead,
):
    permissions = await handler.execute()
    return ApiResponse.success(
        data=permissions, message="Permissions retrieved successfully"
    )


@router.post("/permissions", response_model=ApiResponse[PermissionResponse])
@inject
async def create_permission(
    data: PermissionCreate,
    handler: FromDishka[CreatePermissionCommandHandler],
    _: RequireRoleCreate,
):
    permission = await handler.execute(data)
    return ApiResponse.created(data=permission, message="Permission created successfully")


@router.put("/permissions/{permission_id}", response_model=ApiResponse[PermissionResponse])
@inject
async def update_permission(
    permission_id: int,
    data: PermissionUpdate,
    handler: FromDishka[UpdatePermissionCommandHandler],
    _: RequireRoleUpdate,
):
    permission = await handler.execute(permission_id, data)
    return ApiResponse.success(
        data=permission, message="Permission updated successfully"
    )


@router.delete("/permissions/{permission_id}", response_model=ApiResponse[bool])
@inject
async def delete_permission(
    permission_id: int,
    handler: FromDishka[DeletePermissionCommandHandler],
    _: RequireRoleUpdate,
):
    deleted = await handler.execute(permission_id)
    return ApiResponse.success(data=deleted, message="Permission deleted successfully")


@router.post("/roles/{role_id}/permissions/{permission_id}", response_model=ApiResponse[bool])
@inject
async def assign_permission_to_role(
    role_id: int,
    permission_id: int,
    handler: FromDishka[AssignPermissionToRoleCommandHandler],
    _: RequireRoleUpdate,
):
    result = await handler.execute(role_id, permission_id)
    return ApiResponse.success(data=result, message="Permission assigned successfully")


@router.delete("/roles/{role_id}/permissions/{permission_id}", response_model=ApiResponse[bool])
@inject
async def remove_permission_from_role(
    role_id: int,
    permission_id: int,
    handler: FromDishka[RemovePermissionFromRoleCommandHandler],
    _: RequireRoleUpdate,
):
    result = await handler.execute(role_id, permission_id)
    return ApiResponse.success(data=result, message="Permission removed successfully")


@router.get("/users/{user_id}/roles", response_model=ApiResponse[UserRolesResponse])
@inject
async def get_user_roles(
    user_id: int,
    handler: FromDishka[GetUserRolesQueryHandler],
    _: RequireRoleRead,
):
    roles = await handler.execute(user_id)
    return ApiResponse.success(data=roles, message="User roles retrieved successfully")


@router.put("/users/{user_id}/roles", response_model=ApiResponse[bool])
@inject
async def set_user_roles(
    user_id: int,
    data: UserRolesUpdate,
    handler: FromDishka[SetUserRolesCommandHandler],
    _: RequireRoleUpdate,
):
    result = await handler.execute(user_id, data.role_ids)
    return ApiResponse.success(data=result, message="User roles updated successfully")


@router.post("/roles/{role_id}/api-keys", response_model=ApiResponse[RoleApiKeySecret])
@inject
async def create_api_key(
    role_id: int,
    data: RoleApiKeyCreate,
    handler: FromDishka[CreateRoleApiKeyCommandHandler],
    _: RequireRoleCreate,
):
    key = await handler.execute(data, role_id=role_id)
    return ApiResponse.created(data=key, message="API Key created successfully")


@router.get("/roles/{role_id}/api-keys", response_model=ApiResponse[list[RoleApiKeyResponse]])
@inject
async def list_role_api_keys(
    role_id: int,
    handler: FromDishka[ListRoleApiKeysQueryHandler],
    _: RequireRoleUpdate,
):
    keys = await handler.execute(role_id)
    return ApiResponse.success(data=keys, message="API Keys retrieved successfully")


@router.delete("/api-keys/{api_key_id}", response_model=ApiResponse[bool])
@inject
async def revoke_api_key(
    api_key_id: int,
    handler: FromDishka[RevokeRoleApiKeyCommandHandler],
    _: RequireRoleDelete,
):
    revoked = await handler.execute(api_key_id)
    return ApiResponse.success(data=revoked, message="API Key revoked successfully")
