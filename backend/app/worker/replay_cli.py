"""Replay ``DEAD_LETTER`` outbox events back to ``PENDING``.

Usage:
    python -m app.worker.replay_cli <event_uuid>
    python -m app.worker.replay_cli --all [--event-type <event_type>]
"""

from __future__ import annotations

import argparse
import asyncio

from loguru import logger
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.shared.infrastructure.outbox_repository import AsyncOutboxRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Replay DEAD_LETTER outbox events back to PENDING."
    )
    parser.add_argument(
        "event_uuid",
        nargs="?",
        help="UUID of a single DEAD_LETTER event to replay.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="replay_all",
        help="Replay every DEAD_LETTER event.",
    )
    parser.add_argument(
        "--event-type",
        default=None,
        help="Limit --all to one event_type.",
    )
    return parser


async def run(
    event_uuid: str | None, replay_all: bool, event_type: str | None
) -> int:
    """Execute the replay and return the number of replayed events."""
    engine = create_async_engine(str(settings.SQLALCHEMY_DATABASE_URI))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory.begin() as session:
            repository = AsyncOutboxRepository(session)
            if replay_all:
                count = await repository.replay_all_dead_letters(event_type)
            elif event_uuid:
                await repository.replay_dead_letter(event_uuid)
                count = 1
            else:
                raise ValueError("Provide an <event_uuid> or --all")
    finally:
        await engine.dispose()
    return count


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.replay_all and not args.event_uuid:
        parser.error("Provide an <event_uuid> or --all")
    if args.replay_all and args.event_uuid:
        parser.error("Use either <event_uuid> or --all, not both")

    replayed = asyncio.run(
        run(args.event_uuid, args.replay_all, args.event_type)
    )
    logger.info(f"Replayed {replayed} DEAD_LETTER outbox event(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
