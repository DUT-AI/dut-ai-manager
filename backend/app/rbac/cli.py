"""CLI entrypoint for RBAC Permission Catalog synchronization."""

from __future__ import annotations

import argparse
import asyncio

from loguru import logger
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.rbac.infrastructure.permission_sync import (
    PermissionCatalogSyncService,
    PermissionSyncResult,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="RBAC permission catalog and system role synchronization."
    )
    parser.add_argument(
        "command",
        choices=["sync-permissions"],
        help="Command to execute.",
    )
    return parser


async def run_sync_permissions() -> PermissionSyncResult:
    engine = create_async_engine(str(settings.SQLALCHEMY_DATABASE_URI))
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        service = PermissionCatalogSyncService(session_factory)
        return await service.execute()
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "sync-permissions":
        result = asyncio.run(run_sync_permissions())
        logger.info(
            "Permission catalog synced: created={}, updated={}, deleted={}, "
            "system_roles_ensured={}",
            result.created,
            result.updated,
            result.deleted,
            result.system_roles_ensured,
        )
        return 0
    parser.error(f"Unknown command: {args.command}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
