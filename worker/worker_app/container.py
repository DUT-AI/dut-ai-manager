"""Dishka container wiring for the standalone ``arq`` Worker."""

from __future__ import annotations

from app.auth.providers import AuthProvider
from app.billing.providers import BillingProvider
from app.bonus_point.providers import BonusPointProvider
from app.chatbot.providers import ChatbotProvider
from app.duty.providers import DutyProvider
from app.expense.providers import ExpenseProvider
from app.homework.providers import HomeworkProvider
from app.meeting.providers import MeetingProvider
from app.permission_request.providers import PermissionRequestProvider
from app.rbac.providers import RbacProvider
from app.reminder.providers import ReminderProvider
from app.report.providers import ReportProvider
from app.shared.providers import InfrastructureProvider
from app.team.providers import TeamProvider
from app.user.providers import UserProvider
from app.violation.providers import ViolationProvider
from app.zalo.providers import ZaloProvider
from dishka import AsyncContainer, make_async_container


async def build_container() -> AsyncContainer:
    """Create the Worker's Dishka container with all 16 module providers."""
    return make_async_container(
        InfrastructureProvider(),
        UserProvider(),
        RbacProvider(),
        TeamProvider(),
        AuthProvider(),
        MeetingProvider(),
        HomeworkProvider(),
        DutyProvider(),
        PermissionRequestProvider(),
        ViolationProvider(),
        BonusPointProvider(),
        ZaloProvider(),
        BillingProvider(),
        ExpenseProvider(),
        ReminderProvider(),
        ReportProvider(),
        ChatbotProvider(),
    )


__all__ = ["build_container"]
