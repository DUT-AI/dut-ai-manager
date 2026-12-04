"""
Migrate objects from legacy MinIO to tiered S3 storage (ssd/<key> and hdd/<key>),
excluding deprecated legacy homework files, and rewrite stored file URLs in PostgreSQL.

Usage examples:
  # 1. Dry-run preview (no writes to S3 or DB)
  uv run python -m app.scripts.migrate_minio_to_s3 --dry-run

  # 2. Purge legacy homework from target S3, copy all remaining objects, and update DB URLs
  uv run python -m app.scripts.migrate_minio_to_s3 --url-mode direct

  # 3. Only rewrite PostgreSQL URLs (after objects are already migrated)
  uv run python -m app.scripts.migrate_minio_to_s3 --db-only --url-mode direct
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.parse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from loguru import logger
from sqlalchemy import Connection, create_engine, inspect, text

_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.core.config import settings  # noqa: E402
from app.shared.infrastructure.email_service import EmailService  # noqa: E402
from app.shared.infrastructure.minio_service import (  # noqa: E402
    StorageTier,
    resolve_storage_key,
)

LEGACY_EMAIL_BANNER_FILENAME = (
    "540975150_122103163550994716_7679218897607609211_n (1).png"
)
DEFAULT_EXCLUDED_PREFIXES = "homeworks,homework-submissions,123123"
DEFAULT_SOURCE_BUCKETS = "dut-ai-manager-dev,dut-ai-manager-prod"


@dataclass(frozen=True)
class SourceObjectRef:
    """Reference to an object in legacy MinIO."""

    bucket: str
    key: str
    size: int | None = None


@dataclass(frozen=True)
class RewriteConfig:
    """Configuration for rewriting legacy MinIO URLs to target S3 URLs."""

    source_hosts: set[str]
    excluded_prefixes: set[str]
    url_mode: str
    target_endpoint: str
    target_bucket: str
    backend_public_url: str


@dataclass
class MigrationStats:
    """Aggregated counters for reconciliation reporting."""

    scanned: int = 0
    excluded_legacy: int = 0
    purged_target_legacy: int = 0
    uploaded: int = 0
    skipped_existing: int = 0
    failed: int = 0
    tier_counts: dict[str, int] = field(default_factory=lambda: {"ssd": 0, "hdd": 0})
    tier_bytes: dict[str, int] = field(default_factory=lambda: {"ssd": 0, "hdd": 0})
    prefix_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    db_updated_rows: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def normalize_endpoint(raw_endpoint: str, default_https: bool = True) -> str:
    """Normalize endpoint into full scheme://host[:port] URL."""
    cleaned = raw_endpoint.strip().rstrip("/")
    if cleaned.startswith(("http://", "https://")):
        return cleaned
    scheme = "https" if default_https else "http"
    return f"{scheme}://{cleaned}"


def is_excluded_key(key: str, excluded_prefixes: set[str]) -> bool:
    """Return True if object key belongs to an excluded legacy prefix (e.g. homeworks/)."""
    clean = key.strip().lstrip("/")
    lower = clean.lower()
    if lower.startswith(("ssd/", "hdd/")):
        lower = lower[4:]
    top_prefix = lower.split("/", 1)[0] if "/" in lower else ""
    return bool(top_prefix and top_prefix in excluded_prefixes)


def extract_minio_bucket_and_key(
    url: str | None, source_hosts: set[str]
) -> tuple[str, str] | None:
    """
    Parse a stored URL and return (bucket, decoded_key) if it points to legacy MinIO.
    Returns None for external URLs or already-migrated URLs.
    """
    if not url or not isinstance(url, str):
        return None

    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None

    if parsed.netloc.lower() not in source_hosts:
        return None

    path = parsed.path.lstrip("/")
    if "/" not in path:
        return None

    bucket, raw_key = path.split("/", 1)
    decoded_key = urllib.parse.unquote(raw_key).lstrip("/")
    if not bucket or not decoded_key:
        return None

    return bucket, decoded_key


def build_target_url(
    tiered_key: str,
    *,
    url_mode: str,
    target_endpoint: str,
    target_bucket: str,
    backend_public_url: str,
) -> str:
    """Construct target URL for database persistence according to url_mode."""
    encoded_key = urllib.parse.quote(tiered_key, safe="/")
    if url_mode == "direct":
        return f"{target_endpoint.rstrip('/')}/{target_bucket}/{encoded_key}"
    return f"{backend_public_url.rstrip('/')}/api/v1/storage/files/{encoded_key}"


def rewrite_url_if_minio(
    url: str | None,
    *,
    source_hosts: set[str],
    url_mode: str,
    target_endpoint: str,
    target_bucket: str,
    backend_public_url: str,
    excluded_prefixes: set[str] | None = None,
) -> tuple[str | None, SourceObjectRef | None]:
    """Rewrite a single legacy MinIO URL to its new tiered S3 URL."""
    extracted = extract_minio_bucket_and_key(url, source_hosts)
    if not extracted:
        return url, None

    src_bucket, src_key = extracted
    if excluded_prefixes and is_excluded_key(src_key, excluded_prefixes):
        return None, None

    tiered_key = resolve_storage_key(src_key)
    new_url = build_target_url(
        tiered_key,
        url_mode=url_mode,
        target_endpoint=target_endpoint,
        target_bucket=target_bucket,
        backend_public_url=backend_public_url,
    )
    return new_url, SourceObjectRef(bucket=src_bucket, key=src_key)


def create_s3_client(
    endpoint_url: str,
    access_key: str,
    secret_key: str,
    region_name: str = "us-east-1",
) -> Any:
    """Create a thread-safe boto3 S3 client configured with path style and SigV4."""
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        region_name=region_name,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(
            region_name=region_name,
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=10,
            read_timeout=60,
            max_pool_connections=32,
            retries={"max_attempts": 3},
        ),
    )


def list_bucket_objects(s3_client: Any, bucket: str) -> dict[str, int]:
    """Return {object_key: size_bytes} for all objects in a bucket."""
    objects: dict[str, int] = {}
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            key = item["Key"]
            if key.endswith("/") and item.get("Size", 0) == 0:
                continue
            objects[key] = int(item.get("Size", 0))
    return objects


def purge_excluded_from_target(
    target_s3: Any,
    target_bucket: str,
    existing_target: dict[str, int],
    excluded_prefixes: set[str],
    dry_run: bool,
) -> int:
    """Delete any previously uploaded excluded objects (e.g. legacy homeworks) from target S3."""
    keys_to_purge = [
        k for k in list(existing_target.keys()) if is_excluded_key(k, excluded_prefixes)
    ]
    if not keys_to_purge:
        return 0

    for key in keys_to_purge:
        if not dry_run:
            target_s3.delete_object(Bucket=target_bucket, Key=key)
            existing_target.pop(key, None)

    logger.info(
        f"{'Would purge' if dry_run else 'Purged'} {len(keys_to_purge)} excluded legacy objects from '{target_bucket}'."
    )
    return len(keys_to_purge)


def _resolve_mime_type(key: str, header_ct: str | None) -> str:
    guessed = mimetypes.guess_type(key)[0]
    if header_ct and header_ct != "binary/octet-stream":
        return header_ct
    return guessed or header_ct or "application/octet-stream"


def copy_single_object(
    source_s3: Any,
    target_s3: Any,
    src: SourceObjectRef,
    target_bucket: str,
    target_key: str,
    existing_target_sizes: dict[str, int],
    dry_run: bool,
) -> tuple[str, int, str]:
    """Copy one object from source MinIO to target S3 if not already synced."""
    src_size = src.size
    head_ct: str | None = None

    if src_size is None:
        head = source_s3.head_object(Bucket=src.bucket, Key=src.key)
        src_size = int(head.get("ContentLength", 0))
        head_ct = head.get("ContentType")

    if (
        target_key in existing_target_sizes
        and existing_target_sizes[target_key] == src_size
    ):
        return "skipped", src_size, target_key

    if dry_run:
        return "uploaded", src_size, target_key

    resp = source_s3.get_object(Bucket=src.bucket, Key=src.key)
    body_bytes = resp["Body"].read()
    content_type = _resolve_mime_type(src.key, resp.get("ContentType") or head_ct)

    target_s3.put_object(
        Bucket=target_bucket,
        Key=target_key,
        Body=body_bytes,
        ContentType=content_type,
    )
    return "uploaded", len(body_bytes), target_key


def _process_scalar_column(
    conn: Connection,
    table: str,
    column: str,
    cfg: RewriteConfig,
    apply_updates: bool,
) -> tuple[int, set[SourceObjectRef]]:
    rows = conn.execute(
        text(
            f"SELECT id, {column} FROM {table} "
            f"WHERE {column} IS NOT NULL AND {column} != ''"
        )
    ).fetchall()
    updated = 0
    refs: set[SourceObjectRef] = set()

    for row_id, current_url in rows:
        new_url, src_ref = rewrite_url_if_minio(
            current_url,
            source_hosts=cfg.source_hosts,
            url_mode=cfg.url_mode,
            target_endpoint=cfg.target_endpoint,
            target_bucket=cfg.target_bucket,
            backend_public_url=cfg.backend_public_url,
            excluded_prefixes=cfg.excluded_prefixes,
        )
        if src_ref:
            refs.add(src_ref)
        if new_url and new_url != current_url:
            updated += 1
            if apply_updates:
                conn.execute(
                    text(f"UPDATE {table} SET {column} = :new_url WHERE id = :id"),
                    {"new_url": new_url, "id": row_id},
                )
    return updated, refs


def _rewrite_url_list(
    urls: list[str], cfg: RewriteConfig
) -> tuple[bool, list[str], set[SourceObjectRef]]:
    changed = False
    new_urls: list[str] = []
    refs: set[SourceObjectRef] = set()

    for url in urls:
        rewritten, src_ref = rewrite_url_if_minio(
            url,
            source_hosts=cfg.source_hosts,
            url_mode=cfg.url_mode,
            target_endpoint=cfg.target_endpoint,
            target_bucket=cfg.target_bucket,
            backend_public_url=cfg.backend_public_url,
            excluded_prefixes=cfg.excluded_prefixes,
        )
        if src_ref:
            refs.add(src_ref)
        if rewritten and rewritten != url:
            changed = True
            new_urls.append(rewritten)
        else:
            new_urls.append(url)
    return changed, new_urls, refs


def _process_duty_evidence_column(
    conn: Connection, cfg: RewriteConfig, apply_updates: bool
) -> tuple[int, set[SourceObjectRef]]:
    duty_rows = conn.execute(
        text(
            "SELECT id, evidence_image_urls FROM cleaning_duties "
            "WHERE evidence_image_urls IS NOT NULL "
            "AND jsonb_typeof(evidence_image_urls) = 'array' "
            "AND jsonb_array_length(evidence_image_urls) > 0"
        )
    ).fetchall()
    updated = 0
    all_refs: set[SourceObjectRef] = set()

    for duty_id, raw_urls in duty_rows:
        urls = (
            json.loads(raw_urls) if isinstance(raw_urls, str) else list(raw_urls or [])
        )
        changed, new_urls, row_refs = _rewrite_url_list(urls, cfg)
        all_refs.update(row_refs)
        if changed:
            updated += 1
            if apply_updates:
                conn.execute(
                    text(
                        "UPDATE cleaning_duties "
                        "SET evidence_image_urls = CAST(:urls AS jsonb) "
                        "WHERE id = :id"
                    ),
                    {"urls": json.dumps(new_urls), "id": duty_id},
                )
    return updated, all_refs


def _clear_legacy_homework_urls_if_column_exists(
    conn: Connection, apply_updates: bool
) -> int:
    cols = {c["name"] for c in inspect(conn).get_columns("homeworks")}
    if "file_url" not in cols:
        return 0
    count_row = conn.execute(
        text(
            "SELECT COUNT(*) FROM homeworks "
            "WHERE file_url IS NOT NULL AND file_url != ''"
        )
    ).fetchone()
    count = int(count_row[0]) if count_row else 0
    if count > 0 and apply_updates:
        conn.execute(
            text(
                "UPDATE homeworks SET file_url = NULL "
                "WHERE file_url IS NOT NULL AND file_url != ''"
            )
        )
    return count


def scan_and_rewrite_db_urls(
    db_url: str,
    cfg: RewriteConfig,
    apply_updates: bool,
) -> tuple[dict[str, int], set[SourceObjectRef]]:
    """Scan PostgreSQL URL columns, collect referenced MinIO objects, and optionally update URLs."""
    engine = create_engine(db_url)
    updated_counts: dict[str, int] = {}
    referenced_objects: set[SourceObjectRef] = set()

    scalar_targets = [
        ("users", "avatar_url", "users.avatar_url"),
        ("meeting_participants", "link_image", "meeting_participants.link_image"),
    ]

    with engine.begin() as conn:
        for table, column, label in scalar_targets:
            cnt, refs = _process_scalar_column(conn, table, column, cfg, apply_updates)
            updated_counts[label] = cnt
            referenced_objects.update(refs)

        duty_cnt, duty_refs = _process_duty_evidence_column(conn, cfg, apply_updates)
        updated_counts["cleaning_duties.evidence_image_urls"] = duty_cnt
        referenced_objects.update(duty_refs)

        cleared_hw = _clear_legacy_homework_urls_if_column_exists(conn, apply_updates)
        if cleared_hw:
            updated_counts["homeworks.file_url (cleared legacy)"] = cleared_hw

        if not apply_updates:
            conn.rollback()

    engine.dispose()
    return updated_counts, referenced_objects


def _add_bucket_objects_to_plan(
    source_s3: Any,
    bucket: str,
    excluded_prefixes: set[str],
    copy_plan: dict[str, SourceObjectRef],
    stats: MigrationStats,
) -> None:
    src_objects = list_bucket_objects(source_s3, bucket)
    logger.info(f"Listed {len(src_objects)} objects in source bucket '{bucket}'.")
    for key, size in src_objects.items():
        if is_excluded_key(key, excluded_prefixes):
            stats.excluded_legacy += 1
            continue
        try:
            tiered_key = resolve_storage_key(key)
            copy_plan[tiered_key] = SourceObjectRef(bucket=bucket, key=key, size=size)
        except Exception as exc:
            logger.warning(f"Skipping invalid key '{key}' in '{bucket}': {exc}")


def _build_copy_plan(
    source_s3: Any,
    source_buckets: list[str],
    db_referenced: set[SourceObjectRef],
    excluded_prefixes: set[str],
    stats: MigrationStats,
) -> dict[str, SourceObjectRef]:
    copy_plan: dict[str, SourceObjectRef] = {}
    for bucket in source_buckets:
        _add_bucket_objects_to_plan(
            source_s3, bucket, excluded_prefixes, copy_plan, stats
        )

    for banner_bucket in dict.fromkeys([*source_buckets, "dut-ai-manager-prod"]):
        try:
            head = source_s3.head_object(
                Bucket=banner_bucket, Key=LEGACY_EMAIL_BANNER_FILENAME
            )
            banner_target = resolve_storage_key(
                EmailService.EMAIL_BANNER_KEY, tier=StorageTier.SSD
            )
            copy_plan[banner_target] = SourceObjectRef(
                bucket=banner_bucket,
                key=LEGACY_EMAIL_BANNER_FILENAME,
                size=int(head.get("ContentLength", 0)),
            )
            break
        except ClientError:
            continue

    extra_buckets = {ref.bucket for ref in db_referenced} - set(source_buckets)
    extra_bucket_sizes: dict[str, dict[str, int]] = {
        b: list_bucket_objects(source_s3, b) for b in extra_buckets
    }

    for ref in db_referenced:
        if is_excluded_key(ref.key, excluded_prefixes):
            continue
        tiered_key = resolve_storage_key(ref.key)
        if tiered_key not in copy_plan:
            known_size = extra_bucket_sizes.get(ref.bucket, {}).get(ref.key)
            copy_plan[tiered_key] = SourceObjectRef(
                bucket=ref.bucket, key=ref.key, size=known_size
            )

    return copy_plan


def _populate_plan_stats(
    copy_plan: dict[str, SourceObjectRef], stats: MigrationStats
) -> None:
    stats.scanned = len(copy_plan)
    for target_key, src_ref in copy_plan.items():
        tier = "ssd" if target_key.startswith("ssd/") else "hdd"
        inner_key = target_key[4:]
        top_prefix = inner_key.split("/", 1)[0] if "/" in inner_key else "(root)"
        stats.tier_counts[tier] += 1
        stats.prefix_counts[f"{tier}/{top_prefix}"] += 1
        if src_ref.size is not None:
            stats.tier_bytes[tier] += src_ref.size


def _execute_copy_plan(
    source_s3: Any,
    target_s3: Any,
    copy_plan: dict[str, SourceObjectRef],
    target_bucket: str,
    existing_target: dict[str, int],
    concurrency: int,
    dry_run: bool,
    stats: MigrationStats,
) -> None:
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        futures = {
            pool.submit(
                copy_single_object,
                source_s3,
                target_s3,
                src_ref,
                target_bucket,
                target_key,
                existing_target,
                dry_run,
            ): (target_key, src_ref)
            for target_key, src_ref in copy_plan.items()
        }
        for future in as_completed(futures):
            target_key, src_ref = futures[future]
            try:
                status_str, size_bytes, _ = future.result()
                if src_ref.size is None:
                    tier = "ssd" if target_key.startswith("ssd/") else "hdd"
                    stats.tier_bytes[tier] += size_bytes
                if status_str == "uploaded":
                    stats.uploaded += 1
                else:
                    stats.skipped_existing += 1
            except Exception as exc:
                msg = f"{src_ref.bucket}/{src_ref.key} -> {target_key}: {exc}"
                stats.failed += 1
                stats.errors.append(msg)
                logger.error(f"Failed object migration: {msg}")


def _print_summary(
    args: argparse.Namespace,
    target_endpoint: str,
    effective_url_mode: str,
    final_target_count: int,
    stats: MigrationStats,
) -> None:
    print("\n" + "=" * 72)
    print(f"S3 TIERED MIGRATION SUMMARY ({'DRY-RUN' if args.dry_run else 'COMPLETED'})")
    print("=" * 72)
    print(f"Target Bucket          : {target_endpoint}/{args.target_bucket}")
    print(f"Excluded Legacy Files  : {stats.excluded_legacy}")
    print(f"Purged Legacy on S3    : {stats.purged_target_legacy}")
    print(f"Total Planned Objects  : {stats.scanned}")
    print(
        f"  -> SSD (ssd/<key>)   : {stats.tier_counts['ssd']} objects "
        f"({stats.tier_bytes['ssd'] / (1024 * 1024):.2f} MiB)"
    )
    print(
        f"  -> HDD (hdd/<key>)   : {stats.tier_counts['hdd']} objects "
        f"({stats.tier_bytes['hdd'] / (1024 * 1024):.2f} MiB)"
    )
    print(f"Newly Uploaded         : {stats.uploaded}")
    print(f"Skipped (Already Sync) : {stats.skipped_existing}")
    print(f"Failed                 : {stats.failed}")
    print(f"Target Bucket Objects  : {final_target_count}")
    print("-" * 72)
    print("Prefix Breakdown:")
    for prefix_key, cnt in sorted(
        stats.prefix_counts.items(), key=lambda x: (x[0][:3], -x[1])
    ):
        print(f"  {prefix_key:32s}: {cnt} objects")
    if not args.skip_db:
        print("-" * 72)
        mode_note = (
            "PREVIEW ONLY"
            if (args.dry_run or args.copy_only_skip_db_write)
            else f"UPDATED ({effective_url_mode})"
        )
        print(f"Database URL Rewrites ({mode_note}):")
        for col, cnt in stats.db_updated_rows.items():
            print(f"  {col:36s}: {cnt} rows")
    if stats.errors:
        print("-" * 72)
        print("Errors:")
        for err in stats.errors[:20]:
            print(f"  - {err}")
    print("=" * 72)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Migrate files from legacy MinIO to tiered S3 (ssd/ and hdd/)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview object tiering and DB URL rewrites without writing.",
    )
    parser.add_argument(
        "--source-endpoint",
        default=os.getenv("SOURCE_MINIO_ENDPOINT", ""),
        help="Legacy MinIO endpoint URL (e.g. https://minio.dutai.site).",
    )
    parser.add_argument(
        "--source-access-key",
        default=os.getenv("SOURCE_MINIO_ACCESS_KEY", settings.MINIO_ACCESS_KEY),
        help="Legacy MinIO access key.",
    )
    parser.add_argument(
        "--source-secret-key",
        default=os.getenv("SOURCE_MINIO_SECRET_KEY", settings.MINIO_SECRET_KEY),
        help="Legacy MinIO secret key.",
    )
    parser.add_argument(
        "--source-buckets",
        default=os.getenv("SOURCE_MINIO_BUCKETS", DEFAULT_SOURCE_BUCKETS),
        help="Comma-separated source buckets in legacy MinIO to copy (default: dev + prod).",
    )
    parser.add_argument(
        "--exclude-prefixes",
        default=os.getenv("EXCLUDE_PREFIXES", DEFAULT_EXCLUDED_PREFIXES),
        help="Comma-separated legacy prefixes to exclude and purge from target S3.",
    )
    parser.add_argument(
        "--no-purge-excluded",
        action="store_true",
        help="Do not delete excluded legacy prefixes already present on target S3.",
    )
    parser.add_argument(
        "--source-public-hosts",
        default="minio.dutai.site",
        help="Comma-separated legacy MinIO hostnames to match when rewriting DB URLs.",
    )
    parser.add_argument(
        "--target-endpoint",
        default=settings.effective_s3_endpoint_url,
        help="Target S3 endpoint URL (default: S3_ENDPOINT_URL).",
    )
    parser.add_argument(
        "--target-region",
        default=settings.S3_REGION,
        help="Target S3 region (default: us-east-1).",
    )
    parser.add_argument(
        "--target-bucket",
        default=settings.effective_s3_bucket_name,
        help="Target S3 bucket name (default: S3_BUCKET_NAME).",
    )
    parser.add_argument(
        "--target-access-key",
        default=settings.effective_s3_access_key,
        help="Target S3 access key.",
    )
    parser.add_argument(
        "--target-secret-key",
        default=settings.effective_s3_secret_key,
        help="Target S3 secret key.",
    )
    parser.add_argument(
        "--skip-db",
        action="store_true",
        help="Skip scanning and updating PostgreSQL URLs.",
    )
    parser.add_argument(
        "--db-only",
        action="store_true",
        help="Only rewrite PostgreSQL URLs without listing or copying S3 objects.",
    )
    parser.add_argument(
        "--copy-only-skip-db-write",
        action="store_true",
        help="Scan DB to include referenced objects in S3 copy, but do NOT overwrite DB URLs yet.",
    )
    parser.add_argument(
        "--db-url",
        default=os.getenv("MIGRATION_DATABASE_URL", ""),
        help="Explicit SQLAlchemy PostgreSQL URI (defaults to settings.SQLALCHEMY_DATABASE_URI).",
    )
    parser.add_argument(
        "--url-mode",
        choices=("auto", "direct", "proxy"),
        default="auto",
        help="Target URL format for DB updates: 'direct' or 'proxy'.",
    )
    parser.add_argument(
        "--backend-public-url",
        default=settings.BACKEND_PUBLIC_URL,
        help="Backend public base URL used when url-mode resolves to 'proxy'.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=12,
        help="Number of concurrent S3 copy workers (default: 12).",
    )
    return parser.parse_args()


def _resolve_source_hosts(raw_hosts: str, source_endpoint: str) -> set[str]:
    hosts = {h.strip().lower() for h in raw_hosts.split(",") if h.strip()}
    parsed = urllib.parse.urlparse(source_endpoint).netloc.lower()
    if parsed:
        hosts.add(parsed)
    return hosts


def _run_s3_migration(
    args: argparse.Namespace,
    source_endpoint: str,
    target_endpoint: str,
    excluded_prefixes: set[str],
    db_referenced: set[SourceObjectRef],
    stats: MigrationStats,
) -> int:
    source_s3 = create_s3_client(
        source_endpoint,
        args.source_access_key,
        args.source_secret_key,
        args.target_region,
    )
    target_s3 = create_s3_client(
        target_endpoint,
        args.target_access_key,
        args.target_secret_key,
        args.target_region,
    )
    existing_target = list_bucket_objects(target_s3, args.target_bucket)

    if not args.no_purge_excluded and excluded_prefixes:
        stats.purged_target_legacy = purge_excluded_from_target(
            target_s3,
            args.target_bucket,
            existing_target,
            excluded_prefixes,
            args.dry_run,
        )

    source_buckets = [b.strip() for b in args.source_buckets.split(",") if b.strip()]
    copy_plan = _build_copy_plan(
        source_s3, source_buckets, db_referenced, excluded_prefixes, stats
    )
    _populate_plan_stats(copy_plan, stats)

    _execute_copy_plan(
        source_s3=source_s3,
        target_s3=target_s3,
        copy_plan=copy_plan,
        target_bucket=args.target_bucket,
        existing_target=existing_target,
        concurrency=args.concurrency,
        dry_run=args.dry_run,
        stats=stats,
    )

    return (
        len(existing_target)
        if args.dry_run
        else len(list_bucket_objects(target_s3, args.target_bucket))
    )


def main() -> int:
    args = parse_args()
    raw_src_ep = args.source_endpoint or (
        f"{'https' if settings.MINIO_SECURE else 'http'}://{settings.MINIO_ENDPOINT}"
    )
    source_endpoint = normalize_endpoint(raw_src_ep)
    target_endpoint = normalize_endpoint(args.target_endpoint)
    effective_url_mode = (
        ("direct" if settings.S3_PUBLIC_READ else "proxy")
        if args.url_mode == "auto"
        else args.url_mode
    )
    excluded_prefixes = {
        p.strip().lower() for p in args.exclude_prefixes.split(",") if p.strip()
    }

    rewrite_cfg = RewriteConfig(
        source_hosts=_resolve_source_hosts(args.source_public_hosts, source_endpoint),
        excluded_prefixes=excluded_prefixes,
        url_mode=effective_url_mode,
        target_endpoint=target_endpoint,
        target_bucket=args.target_bucket,
        backend_public_url=args.backend_public_url,
    )

    stats = MigrationStats()
    db_url = args.db_url or str(settings.SQLALCHEMY_DATABASE_URI)

    if args.db_only:
        stats.db_updated_rows, _ = scan_and_rewrite_db_urls(
            db_url, rewrite_cfg, apply_updates=not args.dry_run
        )
        _print_summary(args, target_endpoint, effective_url_mode, 0, stats)
        return 0

    db_referenced: set[SourceObjectRef] = set()
    if not args.skip_db:
        stats.db_updated_rows, db_referenced = scan_and_rewrite_db_urls(
            db_url, rewrite_cfg, apply_updates=False
        )

    final_count = _run_s3_migration(
        args, source_endpoint, target_endpoint, excluded_prefixes, db_referenced, stats
    )

    if not args.skip_db and not args.dry_run and not args.copy_only_skip_db_write:
        if stats.failed > 0:
            logger.error("Aborting DB URL update due to failed S3 object copies.")
            return 1
        stats.db_updated_rows, _ = scan_and_rewrite_db_urls(
            db_url, rewrite_cfg, apply_updates=True
        )

    _print_summary(args, target_endpoint, effective_url_mode, final_count, stats)
    return 1 if stats.failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
