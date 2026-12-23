"""Thin FastAPI router for the ``team`` module."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from app.core.deps import CurrentUser, PermissionChecker
from app.core.permissions import TeamPermission
from app.shared.application.pagination import PaginationParams
from app.shared.application.response import ApiResponse, PaginationMeta
from app.team.application.commands import (
    CreateTeamCommandHandler,
    DeleteTeamCommandHandler,
    UpdateTeamCommandHandler,
)
from app.team.application.dtos import (
    TeamCreate,
    TeamOptionDto,
    TeamResponse,
    TeamUpdate,
)
from app.team.application.queries import (
    GetTeamByIdQueryHandler,
    ListTeamOptionsQueryHandler,
    ListTeamsQueryHandler,
)

router = APIRouter(prefix="/teams", tags=["teams"])

RequireTeamRead = Annotated[CurrentUser, Depends(PermissionChecker(TeamPermission.READ))]
RequireTeamCreate = Annotated[CurrentUser, Depends(PermissionChecker(TeamPermission.CREATE))]
RequireTeamUpdate = Annotated[CurrentUser, Depends(PermissionChecker(TeamPermission.UPDATE))]
RequireTeamDelete = Annotated[CurrentUser, Depends(PermissionChecker(TeamPermission.DELETE))]


@router.get("", response_model=ApiResponse[list[TeamResponse]])
@inject
async def list_teams(
    handler: FromDishka[ListTeamsQueryHandler],
    pagination: Annotated[PaginationParams, Depends()],
    _: RequireTeamRead,
):
    teams, total = await handler.execute(
        page=pagination.page, page_size=pagination.page_size
    )
    meta = PaginationMeta.create(
        page=pagination.page, page_size=pagination.page_size, total=total
    )
    return ApiResponse.success(
        data=teams,
        message="Fetched teams successfully",
        pagination=meta,
    )


@router.get("/options", response_model=ApiResponse[list[TeamOptionDto]])
@inject
async def list_team_options(
    handler: FromDishka[ListTeamOptionsQueryHandler],
    _: RequireTeamRead,
):
    teams = await handler.execute()
    return ApiResponse.success(
        data=teams, message="Fetched team options successfully"
    )


@router.get("/{team_id}", response_model=ApiResponse[TeamResponse])
@inject
async def get_team_by_id(
    team_id: int,
    handler: FromDishka[GetTeamByIdQueryHandler],
    _: RequireTeamRead,
):
    team = await handler.execute(team_id)
    return ApiResponse.success(data=team, message="Fetched team successfully")


@router.post("", response_model=ApiResponse[TeamResponse])
@inject
async def create_team(
    data: TeamCreate,
    handler: FromDishka[CreateTeamCommandHandler],
    _: RequireTeamCreate,
):
    team = await handler.execute(data)
    return ApiResponse.success(data=team, message="Team created successfully")


@router.put("/{team_id}", response_model=ApiResponse[TeamResponse])
@inject
async def update_team(
    team_id: int,
    data: TeamUpdate,
    handler: FromDishka[UpdateTeamCommandHandler],
    _: RequireTeamUpdate,
):
    team = await handler.execute(team_id, data)
    return ApiResponse.success(data=team, message="Team updated successfully")


@router.delete("/{team_id}", response_model=ApiResponse[bool])
@inject
async def delete_team(
    team_id: int,
    handler: FromDishka[DeleteTeamCommandHandler],
    _: RequireTeamDelete,
):
    deleted = await handler.execute(team_id)
    return ApiResponse.success(data=deleted, message="Team deleted successfully")
