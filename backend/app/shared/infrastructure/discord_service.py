"""Discord Bot Service for sending messages."""

import asyncio
from datetime import UTC, datetime
from typing import Optional

import aiohttp
from loguru import logger

from app.core.config import settings


class DiscordServiceError(Exception):
    """Custom exception for Discord service errors."""

    def __init__(self, message: str, status_code: int | None = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class DiscordService:
    """Service for sending messages via Discord Bot API."""

    BASE_URL = "https://discord.com/api/v10"
    MAX_CONCURRENT_REQUESTS = 5
    EMOJI_CACHE_TTL_SECONDS = 300
    REQUEST_TIMEOUT_SECONDS = 10
    _instance: Optional["DiscordService"] = None

    def __new__(cls) -> "DiscordService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        self.bot_token = settings.DISCORD_BOT_TOKEN
        self.headers = {
            "Authorization": f"Bot {self.bot_token}",
            "Content-Type": "application/json",
        }
        self._session: aiohttp.ClientSession | None = None
        self._session_loop: asyncio.AbstractEventLoop | None = None
        self._semaphore: asyncio.Semaphore | None = None
        self._semaphore_loop: asyncio.AbstractEventLoop | None = None
        self._resolved_guild_id: str | None = None
        self._emoji_cache: dict[str, tuple[float, dict[str, tuple[str, bool]]]] = {}

    def _get_session(self) -> aiohttp.ClientSession:
        """Reuse a single aiohttp.ClientSession per running event loop."""
        loop = asyncio.get_running_loop()
        if (
            self._session is None
            or self._session.closed
            or self._session_loop is not loop
        ):
            timeout = aiohttp.ClientTimeout(total=self.REQUEST_TIMEOUT_SECONDS)
            self._session = aiohttp.ClientSession(timeout=timeout)
            self._session_loop = loop
        return self._session

    def _get_semaphore(self) -> asyncio.Semaphore:
        """Limit concurrent outbound Discord requests per running event loop."""
        loop = asyncio.get_running_loop()
        if self._semaphore is None or self._semaphore_loop is not loop:
            self._semaphore = asyncio.Semaphore(self.MAX_CONCURRENT_REQUESTS)
            self._semaphore_loop = loop
        return self._semaphore

    async def _resolve_guild_id(self, guild_id: str | None = None) -> str | None:
        """Resolve guild_id from arg, DISCORD_GUILD_ID, or DISCORD_PERMISSION_ROOM_ID."""
        explicit = (guild_id or settings.DISCORD_GUILD_ID or "").strip()
        if explicit:
            return explicit
        if self._resolved_guild_id:
            return self._resolved_guild_id

        fallback_channel_id = settings.DISCORD_PERMISSION_ROOM_ID.strip()
        if not fallback_channel_id:
            return None

        try:
            session = self._get_session()
            async with self._get_semaphore():
                url = f"{self.BASE_URL}/channels/{fallback_channel_id}"
                async with session.get(url, headers=self.headers) as response:
                    if response.status != 200:
                        return None
                    data = await response.json()
                    resolved = str(data.get("guild_id") or "").strip()
                    if resolved:
                        self._resolved_guild_id = resolved
                        return resolved
        except Exception as exc:
            logger.warning(
                f"DiscordService: failed to resolve guild_id from channel {fallback_channel_id}: {exc}"
            )
        return None

    async def get_guild_emojis(
        self,
        guild_id: str | None = None,
        *,
        force_refresh: bool = False,
    ) -> dict[str, tuple[str, bool]]:
        """Fetch and cache `{emoji_name_lower: (emoji_id, animated)}` from Discord Guild API."""
        target_guild_id = await self._resolve_guild_id(guild_id)
        if not target_guild_id:
            logger.warning(
                "DiscordService: DISCORD_GUILD_ID is not configured; cannot resolve custom emojis."
            )
            return {}

        now = asyncio.get_running_loop().time()
        cached = self._emoji_cache.get(target_guild_id)
        if (
            not force_refresh
            and cached is not None
            and (now - cached[0]) < self.EMOJI_CACHE_TTL_SECONDS
        ):
            return cached[1]

        try:
            session = self._get_session()
            async with self._get_semaphore():
                url = f"{self.BASE_URL}/guilds/{target_guild_id}/emojis"
                async with session.get(url, headers=self.headers) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.warning(
                            f"DiscordService: failed to fetch emojis for guild {target_guild_id}: {error_text}"
                        )
                        return cached[1] if cached is not None else {}
                    emojis = await response.json()
        except Exception as exc:
            logger.warning(
                f"DiscordService: error fetching emojis for guild {target_guild_id}: {exc}"
            )
            return cached[1] if cached is not None else {}

        mapping = {
            str(item["name"]).strip().lower(): (
                str(item["id"]).strip(),
                bool(item.get("animated", False)),
            )
            for item in emojis
            if isinstance(item, dict) and item.get("name") and item.get("id")
        }
        self._emoji_cache[target_guild_id] = (now, mapping)
        return mapping

    @staticmethod
    def _lookup_normalized[T](mapping: dict[str, T], name: str) -> T | None:
        key = name.strip().lower()
        for candidate in (key, key.replace("-", "_"), key.replace("_", "-")):
            if candidate in mapping:
                return mapping[candidate]
        return None

    async def resolve_emoji_url(
        self,
        name: str,
        guild_id: str | None = None,
    ) -> str | None:
        """Resolve a custom guild emoji name into its Discord CDN URL."""
        cleaned = name.strip()
        if not cleaned:
            return None
        emoji_map = await self.get_guild_emojis(guild_id=guild_id)
        emoji_entry = self._lookup_normalized(emoji_map, cleaned)
        if emoji_entry is None:
            logger.warning(f"DiscordService: custom emoji '{cleaned}' not found.")
            return None
        emoji_id, animated = emoji_entry
        ext = "gif" if animated else "png"
        return f"https://cdn.discordapp.com/emojis/{emoji_id}.{ext}?size=128"

    async def send_message_to_user(
        self,
        user_id: str,
        content: str = "",
        embed: dict | None = None,
        file_path: str | None = None,
    ) -> dict:
        """
        Send a direct message to a Discord user.

        Args:
            user_id: The Discord user ID to send the message to.
            content: The message content to send.
            embed: Optional embed dictionary for rich content.
            file_path: Optional local file path to attach directly to Discord.
        """
        try:
            session = self._get_session()
            async with self._get_semaphore():
                # First, create a DM channel with the user
                create_dm_url = f"{self.BASE_URL}/users/@me/channels"
                payload = {"recipient_id": user_id}

                async with session.post(
                    create_dm_url, json=payload, headers=self.headers
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(
                            f"Failed to create DM channel with user {user_id}: {error_text}"
                        )
                        raise DiscordServiceError(
                            f"Failed to create DM channel: {error_text}",
                            status_code=response.status,
                        )

                    dm_channel = await response.json()
                    channel_id = dm_channel["id"]

                return await self._send_to_channel(
                    session=session,
                    channel_id=channel_id,
                    content=content,
                    embed=embed,
                    file_path=file_path,
                )

        except aiohttp.ClientError as e:
            logger.error(f"Network error while sending message to user {user_id}: {e}")
            raise DiscordServiceError(f"Network error: {e}") from e

    async def send_message_to_room(
        self,
        channel_id: str,
        content: str = "",
        embed: dict | None = None,
        file_path: str | None = None,
    ) -> dict:
        """
        Send a message to a Discord channel (room/text channel).

        Args:
            channel_id: The Discord channel ID to send the message to.
            content: The message content to send.
            embed: Optional embed dictionary for rich content.
            file_path: Optional local file path to attach directly to Discord.
        """
        try:
            session = self._get_session()
            async with self._get_semaphore():
                return await self._send_to_channel(
                    session=session,
                    channel_id=channel_id,
                    content=content,
                    embed=embed,
                    file_path=file_path,
                )
        except aiohttp.ClientError as e:
            logger.error(
                f"Network error while sending message to channel {channel_id}: {e}"
            )
            raise DiscordServiceError(f"Network error: {e}") from e

    async def _send_to_channel(
        self,
        session: aiohttp.ClientSession,
        channel_id: str,
        content: str = "",
        embed: dict | None = None,
        file_path: str | None = None,
    ) -> dict:
        """Helper to send message or multipart attachment to a channel."""
        import json
        from pathlib import Path
        from typing import Any

        send_message_url = f"{self.BASE_URL}/channels/{channel_id}/messages"
        message_payload: dict[str, Any] = {"content": content}

        if embed:
            if "timestamp" not in embed:
                embed["timestamp"] = datetime.now(UTC).isoformat()
            message_payload["embeds"] = [embed]

        if file_path:
            path = Path(file_path)
            try:
                file_bytes = await asyncio.to_thread(path.read_bytes)
            except OSError:
                file_bytes = None

            if file_bytes is not None:
                data = aiohttp.FormData()
                data.add_field(
                    "payload_json",
                    json.dumps(message_payload),
                    content_type="application/json",
                )
                data.add_field(
                    "files[0]",
                    file_bytes,
                    filename=path.name,
                )
                headers = {"Authorization": f"Bot {self.bot_token}"}
                async with session.post(
                    send_message_url, data=data, headers=headers
                ) as response:
                    if response.status not in [200, 201]:
                        error_text = await response.text()
                        logger.error(
                            f"Failed to send multipart message to channel {channel_id}: {error_text}"
                        )
                        raise DiscordServiceError(
                            f"Failed to send message: {error_text}",
                            status_code=response.status,
                        )
                    result = await response.json()
                    logger.info(
                        f"Successfully sent multipart message to channel {channel_id}"
                    )
                    return result
            else:
                async with session.post(
                    send_message_url, json=message_payload, headers=self.headers
                ) as response:
                    if response.status not in [200, 201]:
                        error_text = await response.text()
                        logger.error(
                            f"Failed to send message to channel {channel_id}: {error_text}"
                        )
                        raise DiscordServiceError(
                            f"Failed to send message: {error_text}",
                            status_code=response.status,
                        )
                    result = await response.json()
                    logger.info(
                        f"Successfully sent message to channel {channel_id}"
                    )
                    return result
        else:
            async with session.post(
                send_message_url, json=message_payload, headers=self.headers
            ) as response:
                if response.status not in [200, 201]:
                    error_text = await response.text()
                    logger.error(
                        f"Failed to send message to channel {channel_id}: {error_text}"
                    )
                    raise DiscordServiceError(
                        f"Failed to send message: {error_text}",
                        status_code=response.status,
                    )
                result = await response.json()
                logger.info(f"Successfully sent message to channel {channel_id}")
                return result
