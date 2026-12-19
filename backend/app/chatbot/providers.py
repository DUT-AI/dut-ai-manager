"""Dishka provider for the ``chatbot`` module (Tier 10)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.contracts import BillingQueryPort
from app.bonus_point.contracts import BonusPointQueryPort
from app.chatbot.application.commands import (
    DeleteChatSessionCommandHandler,
    SendChatMessageCommandHandler,
)
from app.chatbot.application.ports import ChatRepositoryPort
from app.chatbot.application.queries import (
    GetQuickPromptsQueryHandler,
    GetSessionMessagesQueryHandler,
    ListChatSessionsQueryHandler,
)
from app.chatbot.domain.agent import Agent
from app.chatbot.domain.value_objects import LLMClientPort, ToolRegistryPort
from app.chatbot.infrastructure.llm_client import LLMClient
from app.chatbot.infrastructure.repository import AsyncChatRepository
from app.chatbot.infrastructure.tools import (
    BaseChatbotTool,
    BillingTool,
    BonusPointTool,
    ChatbotToolRegistry,
    DutyTool,
    HomeworkTool,
    MeetingTool,
    PermissionTool,
    PolicyKnowledgeTool,
    ReportTool,
    UserProfileTool,
    ViolationTool,
)
from app.duty.contracts import DutyQueryPort
from app.homework.contracts import HomeworkQueryPort
from app.meeting.contracts import MeetingQueryPort
from app.permission_request.contracts import PermissionQueryPort
from app.report.contracts import ReportQueryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort
from app.violation.contracts import ViolationQueryPort


class ChatbotProvider(Provider):
    """Wires chat repository, LLM client, principal-scoped tools and handlers."""

    @provide(scope=Scope.REQUEST)
    def chat_repository(
        self, session: AsyncSession
    ) -> AsyncChatRepository:
        return AsyncChatRepository(session)

    @provide(scope=Scope.REQUEST)
    def chat_repository_port(
        self, repository: AsyncChatRepository
    ) -> ChatRepositoryPort:
        return repository

    @provide(scope=Scope.APP)
    def llm_client(self) -> LLMClient:
        return LLMClient()

    @provide(scope=Scope.APP)
    def llm_client_port(self, client: LLMClient) -> LLMClientPort:
        return client

    @provide(scope=Scope.REQUEST)
    def chatbot_tool_registry(
        self,
        meeting_query: MeetingQueryPort,
        homework_query: HomeworkQueryPort,
        duty_query: DutyQueryPort,
        permission_query: PermissionQueryPort,
        violation_query: ViolationQueryPort,
        bonus_query: BonusPointQueryPort,
        billing_query: BillingQueryPort,
        report_query: ReportQueryPort,
        user_query: UserQueryPort,
    ) -> ChatbotToolRegistry:
        tools: list[BaseChatbotTool] = [
            MeetingTool(meeting_query),
            HomeworkTool(homework_query),
            DutyTool(duty_query),
            PermissionTool(permission_query),
            ViolationTool(violation_query),
            BonusPointTool(bonus_query),
            BillingTool(billing_query),
            ReportTool(report_query),
            UserProfileTool(user_query),
            PolicyKnowledgeTool(),
        ]
        return ChatbotToolRegistry(tools)

    @provide(scope=Scope.REQUEST)
    def tool_registry_port(
        self, registry: ChatbotToolRegistry
    ) -> ToolRegistryPort:
        return registry

    @provide(scope=Scope.REQUEST)
    def chatbot_agent(
        self,
        llm_client: LLMClientPort,
        tool_registry: ToolRegistryPort,
    ) -> Agent:
        return Agent(llm_client, tool_registry)

    @provide(scope=Scope.REQUEST)
    def send_chat_message_handler(
        self,
        repository: ChatRepositoryPort,
        uow: AsyncUnitOfWork,
        agent: Agent,
    ) -> SendChatMessageCommandHandler:
        return SendChatMessageCommandHandler(repository, uow, agent)

    @provide(scope=Scope.REQUEST)
    def delete_chat_session_handler(
        self,
        repository: ChatRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> DeleteChatSessionCommandHandler:
        return DeleteChatSessionCommandHandler(repository, uow)

    @provide(scope=Scope.REQUEST)
    def list_chat_sessions_handler(
        self, repository: ChatRepositoryPort
    ) -> ListChatSessionsQueryHandler:
        return ListChatSessionsQueryHandler(repository)

    @provide(scope=Scope.REQUEST)
    def get_session_messages_handler(
        self, repository: ChatRepositoryPort
    ) -> GetSessionMessagesQueryHandler:
        return GetSessionMessagesQueryHandler(repository)

    @provide(scope=Scope.REQUEST)
    def get_quick_prompts_handler(self) -> GetQuickPromptsQueryHandler:
        return GetQuickPromptsQueryHandler()


__all__ = ["ChatbotProvider"]
