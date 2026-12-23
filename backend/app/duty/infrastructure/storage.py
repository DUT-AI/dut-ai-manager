"""Adapters for evidence storage and notification idempotency dedup."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.duty.application.ports import EvidenceStoragePort, NotificationDedupPort
from app.shared.domain.exceptions import ValidationDomainError
from app.shared.infrastructure.minio_service import MinioService, StorageTier


class MinioEvidenceStorageAdapter(EvidenceStoragePort):
    def __init__(self, minio_service: MinioService) -> None:
        self._minio = minio_service

    async def upload_file(
        self, *, data: bytes, object_name: str, content_type: str
    ) -> str:
        try:
            return await self._minio.upload_file(
                file_data=data,
                filename=object_name,
                content_type=content_type,
                tier=StorageTier.HDD,
            )
        except Exception as exc:
            raise ValidationDomainError(
                "Không thể tải ảnh minh chứng lên bộ lưu trữ",
                details={"object_name": object_name},
            ) from exc


class SqlNotificationDedupAdapter(NotificationDedupPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def exists(self, *, user_id: int, title: str, content: str) -> bool:
        count = await self._session.scalar(
            text(
                """
                SELECT COUNT(*) FROM notifications
                WHERE user_id = :user_id AND title = :title AND content = :content
                """
            ),
            {"user_id": user_id, "title": title, "content": content},
        )
        return bool(count and int(count) > 0)


__all__ = ["MinioEvidenceStorageAdapter", "SqlNotificationDedupAdapter"]
