"""Storage file access controller — serves non-expiring URLs via S3v4 presigned redirects."""

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.shared.infrastructure.minio_service import MinioService, resolve_storage_key

router = APIRouter(prefix="/storage", tags=["storage"])


@router.get("/files/{object_key:path}", include_in_schema=True)
@inject
async def get_storage_file(
    object_key: str,
    minio_service: FromDishka[MinioService],
) -> RedirectResponse:
    """Redirect stable media URL to a short-lived S3v4 presigned GET URL."""
    normalized_key = resolve_storage_key(object_key)
    presigned_url = await minio_service.get_presigned_url(normalized_key)
    max_age = max(60, settings.S3_PRESIGNED_EXPIRES_SECONDS - 300)
    return RedirectResponse(
        url=presigned_url,
        status_code=307,
        headers={"Cache-Control": f"public, max-age={max_age}"},
    )
