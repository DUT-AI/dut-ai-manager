from typing import Any

import httpx
from loguru import logger

from app.core.config import settings


class QuizApiClient:
    """Infrastructure client for interacting with the external Quiz API system."""

    def __init__(self):
        self.base_url = settings.QUIZ_API_URL.rstrip("/")
        self.api_key = settings.QUIZ_WEBHOOK_SECRET.strip()

    def _get_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def search_lessons(
        self,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        """
        Calls GET /api/v1/external/lessons?search=...&page=...&page_size=...
        Returns {"data": [...], "total": int}.
        """
        url = f"{self.base_url}/api/v1/external/lessons"
        params: dict[str, str | int] = {"page": page, "page_size": page_size}
        if search and search.strip():
            params["search"] = search.strip()
        try:
            async with httpx.AsyncClient(
                timeout=10.0, headers=self._get_headers()
            ) as client:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    payload = response.json()
                    if isinstance(payload, dict):
                        items = payload.get("data")
                        if not isinstance(items, list):
                            items = payload.get("items", [])
                        total = int(payload.get("total", len(items)))
                        return {"data": items, "total": total}
                    if isinstance(payload, list):
                        return {"data": payload, "total": len(payload)}
                    return {"data": [], "total": 0}
                logger.error(
                    f"Quiz lessons search failed: status={response.status_code}, url={url}"
                )
                raise RuntimeError(
                    f"Quiz service error: status {response.status_code}"
                )
        except httpx.RequestError as exc:
            logger.exception(f"Connection failure to Quiz service at {url}: {exc}")
            raise RuntimeError(f"Cannot connect to Quiz service at {url}") from exc

    async def get_game_sessions_for_sync(
        self, game_slug: str
    ) -> list[dict[str, Any]] | None:
        """
        Calls GET /api/v1/game/{game_slug}/sessions-for-sync
        Returns full list of game sessions for sync.
        Returns None if not found (404).
        """
        url = f"{self.base_url}/api/v1/game/{game_slug}/sessions-for-sync"
        try:
            async with httpx.AsyncClient(
                timeout=10.0, headers=self._get_headers()
            ) as client:
                response = await client.get(url)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, list):
                        return data
                    if (
                        isinstance(data, dict)
                        and "data" in data
                        and isinstance(data["data"], list)
                    ):
                        return data["data"]
                    logger.warning(f"Unexpected response structure from {url}: {data}")
                elif response.status_code == 404:
                    return None
                else:
                    logger.warning(
                        f"Quiz game sessions-for-sync request failed: status={response.status_code}, url={url}"
                    )
        except Exception as exc:
            err_msg = str(exc) or repr(exc)
            logger.error(
                f"Error calling Quiz sessions-for-sync ({url}): {type(exc).__name__} - {err_msg}"
            )

        return []

    async def get_homework_submissions_for_sync(
        self, homework_slug: str
    ) -> list[dict[str, Any]] | None:
        """
        Calls GET /api/v1/homeworks/{homework_slug}/submissions-for-sync
        Returns full list of coding submissions for sync.
        Returns None if not found (404).
        """
        url = f"{self.base_url}/api/v1/homeworks/{homework_slug}/submissions-for-sync"
        try:
            async with httpx.AsyncClient(
                timeout=10.0, headers=self._get_headers()
            ) as client:
                response = await client.get(url)
                if response.status_code == 200:
                    res_json = response.json()
                    if (
                        isinstance(res_json, dict)
                        and "data" in res_json
                        and isinstance(res_json["data"], list)
                    ):
                        return res_json["data"]
                    if isinstance(res_json, list):
                        return res_json
                    logger.warning(
                        f"Unexpected response structure from {url}: {res_json}"
                    )
                elif response.status_code == 404:
                    return None
                else:
                    logger.warning(
                        f"Quiz homework submissions-for-sync request failed: status={response.status_code}, url={url}"
                    )
        except Exception as exc:
            err_msg = str(exc) or repr(exc)
            logger.error(
                f"Error calling Quiz submissions-for-sync ({url}): {type(exc).__name__} - {err_msg}"
            )

        return []

    async def get_lesson_exercises(
        self, lesson_slug: str
    ) -> list[dict[str, Any]] | None:
        """
        Calls GET /api/v1/lessons/{lesson_slug}/exercises
        Returns list of coding exercises or None if 404.
        Raises RuntimeError on network or 5xx errors so callers can fail-fast or keep existing catalog.
        """
        url = f"{self.base_url}/api/v1/lessons/{lesson_slug}/exercises"
        try:
            async with httpx.AsyncClient(
                timeout=5.0, headers=self._get_headers()
            ) as client:
                response = await client.get(url)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, dict):
                        if "exercises" in data and isinstance(data["exercises"], list):
                            return data["exercises"]
                        if "data" in data:
                            inner = data["data"]
                            if isinstance(inner, dict) and "exercises" in inner:
                                return inner["exercises"]
                            if isinstance(inner, list):
                                return inner
                    elif isinstance(data, list):
                        return data
                    return []
                if response.status_code == 404:
                    logger.info(
                        f"Quiz lesson '{lesson_slug}' exercises not found (404) at {url}"
                    )
                    return None
                logger.error(
                    f"Quiz lesson exercises request failed: status={response.status_code}, url={url}"
                )
                raise RuntimeError(
                    f"Quiz service error: status {response.status_code}"
                )
        except httpx.RequestError as exc:
            logger.error(
                f"Error calling Quiz lesson exercises ({url}): {type(exc).__name__} - {exc}"
            )
            raise RuntimeError(f"Cannot connect to Quiz service at {url}") from exc

    async def get_lesson_metadata(self, lesson_slug: str) -> dict[str, Any] | None:
        """
        Calls GET /api/v1/lessons/{lesson_slug}/metadata
        Returns lesson readiness metadata or None if lesson not found (404).
        Raises RuntimeError on system/network errors.
        """
        url = f"{self.base_url}/api/v1/lessons/{lesson_slug}/metadata"
        try:
            async with httpx.AsyncClient(
                timeout=5.0, headers=self._get_headers()
            ) as client:
                response = await client.get(url)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, dict):
                        return data.get("data", data)
                    return data
                if response.status_code == 404:
                    logger.info(f"Quiz lesson '{lesson_slug}' not found (404) at {url}")
                    return None
                logger.error(
                    f"Quiz service returned unexpected status {response.status_code} for URL {url}: {response.text}"
                )
                raise RuntimeError(
                    f"Quiz service error: status {response.status_code}"
                )
        except httpx.RequestError as exc:
            logger.exception(f"Connection failure to Quiz service at {url}: {exc}")
            raise RuntimeError(f"Cannot connect to Quiz service at {url}") from exc
