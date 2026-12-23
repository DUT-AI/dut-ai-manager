"""Dishka provider for the ``bonus_point`` module (Tier 7)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.bonus_point.application.commands import (
    AwardBonusPointsCommandHandler,
    CalculateActivityPointsCommandHandler,
    ReverseBonusPointCommandHandler,
)
from app.bonus_point.application.event_handlers import (
    OnBonusPointNotificationHandler,
)
from app.bonus_point.application.ports import (
    BonusPointReadPort,
    BonusPointRepositoryPort,
)
from app.bonus_point.application.queries import (
    GetUserBonusBalanceQueryHandler,
    ListBonusPointsQueryHandler,
)
from app.bonus_point.contracts import BonusPointQueryPort
from app.bonus_point.infrastructure.query_port import SqlBonusPointQueryPort
from app.bonus_point.infrastructure.repository import AsyncBonusPointRepository
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)
from app.user.contracts import UserMonthlyStatsPort, UserQueryPort


class BonusPointProvider(Provider):
    """Wires bonus_point repositories, ports, handlers and consumers."""

    @provide(scope=Scope.REQUEST)
    def bonus_point_repository(
        self, session: AsyncSession
    ) -> AsyncBonusPointRepository:
        return AsyncBonusPointRepository(session)

    @provide(scope=Scope.REQUEST)
    def bonus_point_repository_port(
        self, repository: AsyncBonusPointRepository
    ) -> BonusPointRepositoryPort:
        return repository

    @provide(scope=Scope.REQUEST)
    def sql_bonus_point_query_port(
        self, session: AsyncSession
    ) -> SqlBonusPointQueryPort:
        return SqlBonusPointQueryPort(session)

    @provide(scope=Scope.REQUEST)
    def bonus_point_query_port(
        self, port: SqlBonusPointQueryPort
    ) -> BonusPointQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def bonus_point_read_port(
        self, port: SqlBonusPointQueryPort
    ) -> BonusPointReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def award_bonus_points_handler(
        self,
        repository_port: BonusPointRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
    ) -> AwardBonusPointsCommandHandler:
        return AwardBonusPointsCommandHandler(
            repository_port, uow, monthly_stats
        )

    @provide(scope=Scope.REQUEST)
    def reverse_bonus_point_handler(
        self,
        repository_port: BonusPointRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
    ) -> ReverseBonusPointCommandHandler:
        return ReverseBonusPointCommandHandler(
            repository_port, uow, monthly_stats
        )

    @provide(scope=Scope.REQUEST)
    def calculate_activity_points_handler(
        self,
        repository_port: BonusPointRepositoryPort,
        uow: AsyncUnitOfWork,
        monthly_stats: UserMonthlyStatsPort,
        meeting_query: MeetingQueryPort,
    ) -> CalculateActivityPointsCommandHandler:
        return CalculateActivityPointsCommandHandler(
            repository_port, uow, monthly_stats, meeting_query
        )

    @provide(scope=Scope.REQUEST)
    def list_bonus_points_handler(
        self,
        read_port: BonusPointReadPort,
        user_query: UserQueryPort,
    ) -> ListBonusPointsQueryHandler:
        return ListBonusPointsQueryHandler(read_port, user_query=user_query)

    @provide(scope=Scope.REQUEST)
    def get_user_bonus_balance_handler(
        self, query_port: BonusPointQueryPort
    ) -> GetUserBonusBalanceQueryHandler:
        return GetUserBonusBalanceQueryHandler(query_port)

    @provide(scope=Scope.REQUEST)
    def on_bonus_point_notification_handler(
        self,
        user_query: UserQueryPort,
        dispatcher: AsyncNotificationDispatcher,
    ) -> OnBonusPointNotificationHandler:
        return OnBonusPointNotificationHandler(user_query, dispatcher)


__all__ = ["BonusPointProvider"]
