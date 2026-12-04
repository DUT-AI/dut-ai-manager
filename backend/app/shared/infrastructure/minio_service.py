import urllib.parse
from enum import StrEnum

import aioboto3
from botocore.config import Config
from botocore.exceptions import ClientError
from loguru import logger

from app.core.config import settings
from app.shared.application.response import BadRequestException


class StorageTier(StrEnum):
    """Physical storage tier prefix inside the S3 bucket."""

    SSD = "ssd"
    HDD = "hdd"


SSD_PREFIXES: frozenset[str] = frozenset(
    {
        "avatars",
        "tts",
        "assets",
        "faces",
        "thumbnails",
        "logos",
        "icons",
        "blogs",
        "posts",
        "projects",
        "events",
        "public_events",
    }
)

HDD_PREFIXES: frozenset[str] = frozenset(
    {
        "meetings",
        "duties",
        "resumes",
        "uploads",
        "backups",
        "exports",
        "archives",
        "evidences",
        "attachments",
    }
)

HDD_EXTENSIONS: tuple[str, ...] = (
    ".tar.gz",
    ".zip",
    ".rar",
    ".7z",
    ".tar",
    ".gz",
    ".bz2",
    ".xz",
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".csv",
    ".mp4",
    ".mov",
    ".avi",
    ".mkv",
    ".webm",
    ".m4a",
    ".flac",
)

SMALL_IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".svg",
    ".ico",
)


def sanitize_object_key(filename: str) -> str:
    """Normalize object key and guard against empty keys or path traversal."""
    clean = (filename or "").strip().replace("\\", "/").lstrip("/")
    while "//" in clean:
        clean = clean.replace("//", "/")

    if not clean:
        raise BadRequestException("Storage object key cannot be empty")

    segments = clean.split("/")
    if any(seg in ("..", ".") for seg in segments):
        raise BadRequestException("Invalid storage object key")

    return clean


def infer_storage_tier(filename: str) -> StorageTier:
    """Infer physical storage tier (SSD vs HDD) from key prefix and file extension."""
    clean_key = sanitize_object_key(filename)
    key_lower = clean_key.lower()

    if key_lower.startswith("ssd/"):
        return StorageTier.SSD
    if key_lower.startswith("hdd/"):
        return StorageTier.HDD

    # Heavy archives, documents, and videos always route to HDD
    if key_lower.endswith(HDD_EXTENSIONS):
        return StorageTier.HDD

    prefix = key_lower.split("/", 1)[0] if "/" in key_lower else ""
    if prefix in SSD_PREFIXES:
        return StorageTier.SSD
    if prefix in HDD_PREFIXES:
        return StorageTier.HDD

    # Non-TTS standalone audio files route to HDD
    if key_lower.endswith((".wav", ".mp3", ".ogg")):
        return StorageTier.HDD

    # Root-level small static images (e.g. email banners) route to SSD
    if not prefix and key_lower.endswith(SMALL_IMAGE_EXTENSIONS):
        return StorageTier.SSD

    return StorageTier.HDD


def resolve_storage_key(filename: str, tier: StorageTier | str | None = None) -> str:
    """Ensure object key starts with 'ssd/' or 'hdd/' without duplicating prefixes."""
    clean_key = sanitize_object_key(filename)
    key_lower = clean_key.lower()

    if key_lower.startswith("ssd/"):
        return f"ssd/{clean_key[4:]}"
    if key_lower.startswith("hdd/"):
        return f"hdd/{clean_key[4:]}"

    resolved_tier = (
        StorageTier(tier.lower())
        if isinstance(tier, str)
        else (tier or infer_storage_tier(clean_key))
    )
    return f"{resolved_tier.value}/{clean_key}"


class MinioService:
    """Service for handling asynchronous file operations on S3-compatible tiered storage."""

    def __init__(self):
        self.session = aioboto3.Session()
        self.bucket_name = settings.effective_s3_bucket_name
        self.endpoint_url = settings.effective_s3_endpoint_url
        self.region_name = settings.S3_REGION
        self.aws_access_key_id = settings.effective_s3_access_key
        self.aws_secret_access_key = settings.effective_s3_secret_key
        self.boto_config = Config(
            region_name=self.region_name,
            signature_version=settings.S3_SIGNATURE_VERSION,
            s3={"addressing_style": settings.S3_ADDRESSING_STYLE},
            connect_timeout=5,
            read_timeout=30,
            retries={"max_attempts": 2},
        )
        logger.debug(
            f"S3 Storage service initialized with endpoint: {self.endpoint_url}, "
            f"region: {self.region_name}, bucket: {self.bucket_name}"
        )

    def _get_client(self):
        """Create an async S3 client context manager."""
        return self.session.client(
            "s3",
            endpoint_url=self.endpoint_url,
            region_name=self.region_name,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            config=self.boto_config,
        )

    async def ensure_bucket_exists(self) -> None:
        """Verify bucket exists, attempting creation only if permitted."""
        try:
            async with self._get_client() as s3:
                try:
                    await s3.head_bucket(Bucket=self.bucket_name)
                except ClientError:
                    await s3.create_bucket(Bucket=self.bucket_name)
                    logger.info(f"Created S3 bucket: {self.bucket_name}")
        except Exception as e:
            logger.warning(f"Could not verify/create bucket {self.bucket_name}: {e}")

    async def upload_file(
        self,
        file_data: bytes,
        filename: str,
        content_type: str = "application/octet-stream",
        tier: StorageTier | str | None = None,
    ) -> str:
        """
        Upload file to S3 under ssd/<key> or hdd/<key> and return its accessible URL.
        """
        object_key = resolve_storage_key(filename, tier=tier)
        try:
            async with self._get_client() as s3:
                await s3.put_object(
                    Bucket=self.bucket_name,
                    Key=object_key,
                    Body=file_data,
                    ContentType=content_type,
                )
                logger.info(f"Uploaded file to S3: {self.bucket_name}/{object_key}")
                return self.get_public_url(object_key)
        except BadRequestException:
            raise
        except Exception as e:
            logger.error(f"Failed to upload file {object_key} to S3: {e}")
            raise BadRequestException(f"Failed to upload file to storage: {e}") from e

    def get_public_url(
        self, filename: str, tier: StorageTier | str | None = None
    ) -> str:
        """
        Build stable URL for accessing an uploaded S3 object.
        Uses direct S3 URL when S3_PUBLIC_READ=True, or backend presigned redirect route otherwise.
        """
        object_key = resolve_storage_key(filename, tier=tier)
        encoded_key = urllib.parse.quote(object_key, safe="/")
        if settings.S3_PUBLIC_READ:
            return f"{self.endpoint_url}/{self.bucket_name}/{encoded_key}"
        base_url = settings.BACKEND_PUBLIC_URL.rstrip("/")
        return f"{base_url}/api/v1/storage/files/{encoded_key}"

    async def get_presigned_url(
        self,
        filename: str,
        expires_in: int | None = None,
        tier: StorageTier | str | None = None,
    ) -> str:
        """Generate a temporary S3v4 presigned GET URL for an object."""
        object_key = resolve_storage_key(filename, tier=tier)
        ttl = expires_in or settings.S3_PRESIGNED_EXPIRES_SECONDS
        async with self._get_client() as s3:
            return await s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket_name, "Key": object_key},
                ExpiresIn=ttl,
            )

    async def delete_file(
        self, filename: str, tier: StorageTier | str | None = None
    ) -> bool:
        """Delete a file from S3."""
        object_key = resolve_storage_key(filename, tier=tier)
        try:
            async with self._get_client() as s3:
                await s3.delete_object(Bucket=self.bucket_name, Key=object_key)
                logger.info(f"Deleted file from S3: {self.bucket_name}/{object_key}")
                return True
        except Exception as e:
            logger.error(f"Failed to delete file {object_key} from S3: {e}")
            return False

    async def file_exists(
        self, filename: str, tier: StorageTier | str | None = None
    ) -> bool:
        """Check if a file exists in S3."""
        object_key = resolve_storage_key(filename, tier=tier)
        try:
            async with self._get_client() as s3:
                await s3.head_object(Bucket=self.bucket_name, Key=object_key)
                return True
        except ClientError:
            return False
        except Exception as e:
            logger.debug(f"Error checking file existence in S3 ({object_key}): {e}")
            return False

    async def get_file_bytes(
        self, filename: str, tier: StorageTier | str | None = None
    ) -> bytes | None:
        """Download file content from S3 as raw bytes."""
        object_key = resolve_storage_key(filename, tier=tier)
        try:
            async with self._get_client() as s3:
                response = await s3.get_object(Bucket=self.bucket_name, Key=object_key)
                async with response["Body"] as stream:
                    return await stream.read()
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code")
            if error_code in ("404", "NoSuchKey"):
                return None
            logger.error(f"Failed to get file {object_key} from S3: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error getting file {object_key} from S3: {e}")
            return None
