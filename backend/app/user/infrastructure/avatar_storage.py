"""Adapter binding avatar uploads to Minio shared infrastructure."""

from __future__ import annotations

from app.shared.infrastructure.minio_service import MinioService, StorageTier
from app.user.application.ports import AvatarStoragePort


class MinioAvatarStorageAdapter(AvatarStoragePort):
    def __init__(self, minio_service: MinioService) -> None:
        self._minio = minio_service

    async def upload_avatar(
        self, file_data: bytes, filename: str, content_type: str
    ) -> str:
        return await self._minio.upload_file(
            file_data=file_data,
            filename=filename,
            content_type=content_type or "image/jpeg",
            tier=StorageTier.SSD,
        )


__all__ = ["MinioAvatarStorageAdapter"]
