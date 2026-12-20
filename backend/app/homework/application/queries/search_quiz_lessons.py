"""Proxy query handlers for searching Quiz lessons and fetching lesson catalogs."""

from __future__ import annotations

import asyncio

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
        items: list[QuizLessonDto] = []
        for row in raw.get("data", []):
            if not isinstance(row, dict) or not row.get("slug"):
                continue
            items.append(
                QuizLessonDto(
                    slug=str(row["slug"]),
                    name=str(row.get("name") or row.get("title") or row["slug"]),
                    url=row.get("url") or f"/lessons/{row['slug']}",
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
        return QuizLessonCatalogDto(
            slug=str(metadata.get("slug") or slug),
            name=str(metadata.get("name") or slug),
            url=metadata.get("url") or f"/lessons/{slug}",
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
