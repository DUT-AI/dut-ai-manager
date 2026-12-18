"""Pure query Value Objects shared by every layer.

This module is part of ``app/shared/domain`` and therefore MUST stay free of
``sqlalchemy``/``fastapi``. The SQLAlchemy compilation of these value objects
now lives in ``app.shared.infrastructure.sqlalchemy_query_builder``.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, ClassVar, Union

from app.core.queries.query_support.exceptions import PaginationError


@dataclass(frozen=True, slots=True, kw_only=True)
class OffsetPaginationParams:
    MAX_INT32: ClassVar[int] = 2**31 - 1

    limit: int
    offset: int

    def __post_init__(self) -> None:
        self._validate(limit=self.limit, offset=self.offset)

    @classmethod
    def _validate(cls, limit: int, offset: int) -> None:
        if limit <= 0:
            raise PaginationError(f"Limit must be greater than 0, got {limit}")
        if limit > cls.MAX_INT32:
            raise PaginationError(
                f"Limit cannot be greater than {cls.MAX_INT32}, got {limit}"
            )
        if offset < 0:
            raise PaginationError(f"Offset must be non-negative, got {offset}")
        if offset > cls.MAX_INT32:
            raise PaginationError(
                f"Offset cannot be greater than {cls.MAX_INT32}, got {offset}"
            )

    @classmethod
    def from_page(cls, page: int, page_size: int) -> "OffsetPaginationParams":
        if page < 1:
            raise PaginationError(
                f"Page must be greater than or equal to 1, got {page}"
            )
        offset = (page - 1) * page_size
        return cls(limit=page_size, offset=offset)


class SortingOrder(StrEnum):
    ASC = "ASC"
    DESC = "DESC"


@dataclass(frozen=True, slots=True, kw_only=True)
class SortingParams:
    field: str
    order: SortingOrder


class FilterOperator(StrEnum):
    EQ = "eq"
    NE = "ne"
    GT = "gt"
    LT = "lt"
    GTE = "gte"
    LTE = "lte"
    LIKE = "like"
    IN = "in"
    IS_NULL = "is_null"
    MONTH_EQ = "month_eq"
    YEAR_EQ = "year_eq"


class LogicOperator(StrEnum):
    AND = "AND"
    OR = "OR"


@dataclass(frozen=True, slots=True, kw_only=True)
class FilterCriterion:
    field: str
    operator: FilterOperator
    value: Any = None


@dataclass(frozen=True, slots=True, kw_only=True)
class FilterGroup:
    logic: LogicOperator
    elements: list[Union[FilterCriterion, "FilterGroup"]]


@dataclass(frozen=True, slots=True, kw_only=True)
class QuerySupport:
    pagination: OffsetPaginationParams | None = None
    sorting: list[SortingParams] | None = None
    filters: FilterGroup | FilterCriterion | None = None
    include: list[str] | None = None


__all__ = [
    "FilterCriterion",
    "FilterGroup",
    "FilterOperator",
    "LogicOperator",
    "OffsetPaginationParams",
    "QuerySupport",
    "SortingOrder",
    "SortingParams",
]
