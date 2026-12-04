import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.config import settings
from app.shared.application.response import BadRequestException
from app.shared.infrastructure.minio_service import (
    MinioService,
    StorageTier,
    infer_storage_tier,
    resolve_storage_key,
)


@pytest.mark.parametrize(
    ("key", "expected_tier"),
    [
        ("avatars/1_20261205_000000.jpg", StorageTier.SSD),
        ("tts/users/user_1_checkin_v9.wav", StorageTier.SSD),
        ("tts/system/invalid_card.wav", StorageTier.SSD),
        ("assets/email-banner.png", StorageTier.SSD),
        ("faces/member_10.jpg", StorageTier.SSD),
        ("blogs/cover.png", StorageTier.SSD),
        ("banner (1).png", StorageTier.SSD),
        ("meetings/checkin_bulk_20261205_cam.jpg", StorageTier.HDD),
        ("duties/12/20261205_010101.jpg", StorageTier.HDD),
        ("resumes/cv.pdf", StorageTier.HDD),
        ("uploads/raw_photo.JPG", StorageTier.HDD),
        ("archives/export_backup.zip", StorageTier.HDD),
        ("recordings/meeting_audio.wav", StorageTier.HDD),
    ],
)
def test_infer_storage_tier(key: str, expected_tier: StorageTier):
    assert infer_storage_tier(key) == expected_tier


def test_resolve_storage_key_prevents_duplicate_prefixes():
    assert resolve_storage_key("avatars/1.jpg") == "ssd/avatars/1.jpg"
    assert resolve_storage_key("ssd/avatars/1.jpg") == "ssd/avatars/1.jpg"
    assert resolve_storage_key("/hdd/duties/5/a.jpg") == "hdd/duties/5/a.jpg"
    assert (
        resolve_storage_key("custom/photo.jpg", tier=StorageTier.SSD)
        == "ssd/custom/photo.jpg"
    )


@pytest.mark.parametrize(
    "bad_key", ["", "   ", "../secret.txt", "avatars/../../etc/passwd"]
)
def test_resolve_storage_key_rejects_invalid_keys(bad_key: str):
    with pytest.raises(BadRequestException):
        resolve_storage_key(bad_key)


def test_minio_service_s3_upload_and_cache_read_use_tiered_keys():
    mock_s3_client = AsyncMock()
    mock_body = AsyncMock()
    mock_body.read = AsyncMock(return_value=b"RIFF_WAV_DATA")
    mock_body.__aenter__ = AsyncMock(return_value=mock_body)
    mock_body.__aexit__ = AsyncMock(return_value=False)
    mock_s3_client.get_object = AsyncMock(return_value={"Body": mock_body})
    mock_s3_client.generate_presigned_url = AsyncMock(
        return_value="https://s3.dutai.io.vn/manage-dev/ssd/avatars/1.jpg?X-Amz-Signature=abc"
    )

    mock_ctx = AsyncMock()
    mock_ctx.__aenter__ = AsyncMock(return_value=mock_s3_client)
    mock_ctx.__aexit__ = AsyncMock(return_value=False)

    with (
        patch.object(settings, "S3_ENDPOINT_URL", "https://s3.dutai.io.vn"),
        patch.object(settings, "S3_REGION", "us-east-1"),
        patch.object(settings, "S3_BUCKET_NAME", "manage-dev"),
        patch.object(settings, "S3_ACCESS_KEY", "ak_test"),
        patch.object(settings, "S3_SECRET_KEY", "sk_test"),
        patch.object(settings, "S3_ADDRESSING_STYLE", "path"),
        patch.object(settings, "S3_SIGNATURE_VERSION", "s3v4"),
        patch.object(settings, "S3_PUBLIC_READ", False),
        patch.object(settings, "BACKEND_PUBLIC_URL", "https://manage.dutai.io.vn"),
    ):
        service = MinioService()
        assert service.endpoint_url == "https://s3.dutai.io.vn"
        assert service.bucket_name == "manage-dev"
        assert service.region_name == "us-east-1"
        assert service.boto_config.signature_version == "s3v4"
        assert service.boto_config.s3 == {"addressing_style": "path"}

        service._get_client = MagicMock(return_value=mock_ctx)

        avatar_url = asyncio.run(
            service.upload_file(
                file_data=b"img-bytes",
                filename="avatars/1.jpg",
                content_type="image/jpeg",
                tier=StorageTier.SSD,
            )
        )
        assert (
            avatar_url
            == "https://manage.dutai.io.vn/api/v1/storage/files/ssd/avatars/1.jpg"
        )
        mock_s3_client.put_object.assert_awaited_once_with(
            Bucket="manage-dev",
            Key="ssd/avatars/1.jpg",
            Body=b"img-bytes",
            ContentType="image/jpeg",
        )

        # Verify TTS read resolves 'tts/...' to 'ssd/tts/...'
        wav_bytes = asyncio.run(service.get_file_bytes("tts/users/user_1.wav"))
        assert wav_bytes == b"RIFF_WAV_DATA"
        mock_s3_client.get_object.assert_awaited_once_with(
            Bucket="manage-dev",
            Key="ssd/tts/users/user_1.wav",
        )

        # Verify direct S3 URL mode when S3_PUBLIC_READ=True
        with patch.object(settings, "S3_PUBLIC_READ", True):
            direct_url = service.get_public_url("duties/5/proof 1.jpg")
            assert (
                direct_url
                == "https://s3.dutai.io.vn/manage-dev/hdd/duties/5/proof%201.jpg"
            )


def test_storage_controller_presigned_redirect():
    from dishka import Provider, Scope, make_async_container, provide
    from dishka.integrations.fastapi import setup_dishka
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.shared.storage_controller import router as storage_router

    mock_minio = MagicMock(spec=MinioService)
    mock_minio.get_presigned_url = AsyncMock(
        return_value="https://s3.dutai.io.vn/manage-dev/ssd/avatars/1.jpg?X-Amz-Signature=xyz"
    )

    class TestStorageProvider(Provider):
        @provide(scope=Scope.APP)
        def get_minio(self) -> MinioService:
            return mock_minio

    test_app = FastAPI()
    test_app.include_router(storage_router, prefix="/api/v1")
    setup_dishka(make_async_container(TestStorageProvider()), test_app)

    with TestClient(test_app) as client:
        response = client.get(
            "/api/v1/storage/files/ssd/avatars/1.jpg", follow_redirects=False
        )

    assert response.status_code == 307
    assert (
        response.headers["location"]
        == "https://s3.dutai.io.vn/manage-dev/ssd/avatars/1.jpg?X-Amz-Signature=xyz"
    )
    assert "public, max-age=" in response.headers["cache-control"]
    mock_minio.get_presigned_url.assert_awaited_once_with("ssd/avatars/1.jpg")
