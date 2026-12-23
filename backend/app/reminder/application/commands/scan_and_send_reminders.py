"""ScanAndSendRemindersCommandHandler — deduplicated reminder scan."""

from __future__ import annotations

from datetime import UTC, datetime

from app.reminder.application.dtos import (
    ReminderScanDetailDto,
    TriggerReminderScanResponseDto,
)
from app.reminder.application.reminder_dispatcher import ReminderDispatcher
from app.reminder.application.scanners.base_scanner import BaseTaskScanner
from app.reminder.domain.entity import Notification, ReminderStatus
from app.reminder.domain.repository import NotificationRepositoryPort
from app.shared.domain.datetime_types import ensure_utc


class ScanAndSendRemindersCommandHandler:
    def __init__(
        self,
        scanners: list[BaseTaskScanner],
        dispatcher: ReminderDispatcher,
        notification_repo: NotificationRepositoryPort,
    ) -> None:
        self._scanners = scanners
        self._dispatcher = dispatcher
        self._notification_repo = notification_repo

    async def execute(
        self,
        dry_run: bool = False,
        now: datetime | None = None,
    ) -> TriggerReminderScanResponseDto:
        now_utc = ensure_utc(now) if now is not None else datetime.now(UTC)
        total_scanned = 0
        total_sent = 0
        total_skipped = 0
        total_failed = 0
        details: list[ReminderScanDetailDto] = []

        for scanner in self._scanners:
            candidates = await scanner.scan_pending_tasks(now_utc)
            total_scanned += len(candidates)
            for task in candidates:
                for stage in task.stages:
                    if await self._notification_repo.has_reminder_been_sent(
                        task.task_type,
                        task.task_id,
                        task.user_id,
                        stage,
                    ):
                        total_skipped += 1
                        continue
                    last_sent = await self._notification_repo.get_last_reminder_time(
                        task.task_type,
                        task.task_id,
                        task.user_id,
                    )
                    if Notification.is_within_cooldown(
                        last_sent_at=last_sent,
                        now=now_utc,
                        stage=stage,
                    ):
                        total_skipped += 1
                        continue
                    if dry_run:
                        total_sent += 1
                        details.append(
                            ReminderScanDetailDto(
                                task_type=task.task_type,
                                task_id=task.task_id,
                                user_id=task.user_id,
                                stage=stage,
                                status=ReminderStatus.SENT,
                            )
                        )
                        continue
                    status = await self._dispatcher.dispatch(
                        task_type=task.task_type,
                        task_id=task.task_id,
                        task_title=task.task_title,
                        user_id=task.user_id,
                        deadline=task.deadline,
                        stage=stage,
                        action_url=task.action_url,
                        now=now_utc,
                    )
                    if status == ReminderStatus.SENT:
                        total_sent += 1
                    else:
                        total_failed += 1
                    details.append(
                        ReminderScanDetailDto(
                            task_type=task.task_type,
                            task_id=task.task_id,
                            user_id=task.user_id,
                            stage=stage,
                            status=status,
                        )
                    )
        return TriggerReminderScanResponseDto(
            scanned_at=now_utc,
            total_tasks_scanned=total_scanned,
            total_reminders_sent=total_sent,
            total_skipped_already_sent=total_skipped,
            total_failed=total_failed,
            details=details,
        )


__all__ = ["ScanAndSendRemindersCommandHandler"]
