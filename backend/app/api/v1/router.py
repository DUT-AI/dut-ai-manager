from fastapi import APIRouter

from app.auth.controller import router as auth_router
from app.billing.controller import router as billing_router
from app.bonus_point.controller import router as bonus_point_router
from app.chatbot.controller import router as chatbot_router
from app.duty.controller import router as duty_router
from app.expense.controller import router as expense_router
from app.homework.controller import (
    router as homework_router,
)
from app.meeting.controller import router as meeting_router
from app.permission_request.controller import router as permission_request_router
from app.rbac.controller import router as rbac_router
from app.reminder.controller import router as notification_router
from app.report.controller import router as report_router
from app.shared.storage_controller import router as storage_router
from app.team.controller import router as team_router
from app.user.controller import router as user_router
from app.violation.controller import router as violation_router
from app.zalo.controller import (
    bot_router as zalo_bot_router,
)
from app.zalo.controller import (
    router as zalo_router,
)

api_v1_router = APIRouter(prefix="/api/v1")

# List of routers to include
routers = [
    auth_router,
    bonus_point_router,
    permission_request_router,
    report_router,
    rbac_router,
    user_router,
    violation_router,
    team_router,
    homework_router,
    meeting_router,
    duty_router,
    zalo_router,
    zalo_bot_router,
    billing_router,
    expense_router,
    notification_router,
    chatbot_router,
    storage_router,
]

# Include all routers in a single loop
for router in routers:
    api_v1_router.include_router(router)
