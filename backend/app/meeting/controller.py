"""Composite root router for the Meeting domain."""

from fastapi import APIRouter

from app.meeting.controllers.attendance_controller import router as attendance_router
from app.meeting.controllers.dependencies import (
    check_meeting_evaluation_permission,
    check_meeting_ownership,
)
from app.meeting.controllers.evaluation_controller import router as evaluation_router
from app.meeting.controllers.meeting_controller import router as meeting_router

router = APIRouter()

router.include_router(attendance_router)
router.include_router(evaluation_router)
router.include_router(meeting_router)

__all__ = [
    "check_meeting_evaluation_permission",
    "check_meeting_ownership",
    "router",
]
