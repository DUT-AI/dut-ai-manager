"""Proxy query handlers for searching Quiz lessons and fetching lesson catalogs."""

from __future__ import annotations

import asyncio

from app.core.config import settings
from app.homework.application.dtos.homework_dtos import (
    QuizExerciseItemDto,
    QuizLessonCatalogDto,
    QuizLessonDto,
    QuizLessonListResponse,
)
from app.homework.infrastructure.quiz_api import QuizApiClient
from app.shared.domain.exceptions import EntityNotFoundError


class SearchQuizLessonsQueryHandler:
    def __init__(self, quiz_api: QuizApiClient) -> None:
        self._quiz_api = quiz_api

    async def execute(
        self,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> QuizLessonListResponse:
        raw = await self._quiz_api.search_lessons(
            search=search, page=page, page_size=page_size
        )
        base_url = settings.QUIZ_API_URL.rstrip("/")
        items: list[QuizLessonDto] = []
        for row in raw.get("data", []):
            if not isinstance(row, dict) or not row.get("slug"):
                continue
            raw_url = row.get("url") or f"/lessons/{row['slug']}"
            full_url = f"{base_url}{raw_url}" if str(raw_url).startswith("/") else str(raw_url)
            items.append(
                QuizLessonDto(
                    slug=str(row["slug"]),
                    name=str(row.get("name") or row.get("title") or row["slug"]),
                    url=full_url,
                    has_coding=bool(row.get("has_coding", False)),
                    coding_count=int(row.get("coding_count", 0) or 0),
                    has_game=bool(row.get("has_game", False)),
                    game_question_count=int(row.get("game_question_count", 0) or 0),
                )
            )
        return QuizLessonListResponse(
            data=items,
            total=int(raw.get("total", len(items))),
        )


class GetQuizLessonCatalogQueryHandler:
    def __init__(self, quiz_api: QuizApiClient) -> None:
        self._quiz_api = quiz_api

    async def execute(self, slug: str) -> QuizLessonCatalogDto:
        metadata, raw_exercises = await asyncio.gather(
            self._quiz_api.get_lesson_metadata(slug),
            self._quiz_api.get_lesson_exercises(slug),
        )
        if metadata is None:
            raise EntityNotFoundError(
                f"Bài học '{slug}' không tồn tại trên hệ thống Quiz.",
                details={"slug": slug},
            )
        exercises: list[QuizExerciseItemDto] = []
        for idx, ex in enumerate(raw_exercises or []):
            if not isinstance(ex, dict) or not ex.get("id"):
                continue
            exercises.append(
                QuizExerciseItemDto(
                    id=str(ex["id"]),
                    title=str(ex.get("title") or f"Bài tập {idx + 1}"),
                    order_index=int(ex.get("order_index") or (idx + 1)),
                )
            )
        base_url = settings.QUIZ_API_URL.rstrip("/")
        raw_url = metadata.get("url") or f"/lessons/{slug}"
        full_url = f"{base_url}{raw_url}" if str(raw_url).startswith("/") else str(raw_url)
        return QuizLessonCatalogDto(
            slug=str(metadata.get("slug") or slug),
            name=str(metadata.get("name") or slug),
            url=full_url,
            has_coding=bool(metadata.get("has_coding", len(exercises) > 0)),
            coding_count=int(metadata.get("coding_count", len(exercises)) or 0),
            has_game=bool(metadata.get("has_game", False)),
            game_question_count=int(metadata.get("game_question_count", 0) or 0),
            is_ready=bool(metadata.get("is_ready", True)),
            exercises=exercises,
        )


__all__ = [
    "GetQuizLessonCatalogQueryHandler",
    "SearchQuizLessonsQueryHandler",
]
