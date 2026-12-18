"""SQLAlchemy compilation for the pure query Value Objects.

All persistence-specific code was moved out of
``app.shared.domain.query_support`` (Phase 2 architecture boundary).
"""

from typing import Any

from sqlalchemy import and_, extract, or_
from sqlalchemy.orm import joinedload

from app.shared.domain.query_support import (
    FilterCriterion,
    FilterGroup,
    FilterOperator,
    LogicOperator,
    QuerySupport,
    SortingOrder,
)


def _apply_filters(model: Any, group: FilterGroup) -> Any:  # noqa: C901
    """Recursively convert a :class:`FilterGroup` into SQLAlchemy clauses."""
    clauses = []
    for element in group.elements:
        if isinstance(element, FilterGroup):
            clauses.append(_apply_filters(model, element))
            continue

        col = getattr(model, element.field)
        op = element.operator
        val = element.value

        if op == FilterOperator.EQ:
            clauses.append(col == val)
        elif op == FilterOperator.NE:
            clauses.append(col != val)
        elif op == FilterOperator.GT:
            clauses.append(col > val)
        elif op == FilterOperator.LT:
            clauses.append(col < val)
        elif op == FilterOperator.GTE:
            clauses.append(col >= val)
        elif op == FilterOperator.LTE:
            clauses.append(col <= val)
        elif op == FilterOperator.LIKE:
            clauses.append(col.like(f"%{val}%"))
        elif op == FilterOperator.IN:
            clauses.append(col.in_(val))
        elif op == FilterOperator.IS_NULL:
            clauses.append(col.is_(None))
        elif op == FilterOperator.MONTH_EQ:
            clauses.append(extract("month", col) == val)
        elif op == FilterOperator.YEAR_EQ:
            clauses.append(extract("year", col) == val)

    if not clauses:
        return True

    if group.logic == LogicOperator.OR:
        return or_(*clauses)
    return and_(*clauses)


def apply_query_support(  # noqa: C901
    stmt: Any, model: Any, support: QuerySupport
) -> Any:
    """Apply filters, sorting, pagination and eager loading to a statement."""
    if support.include:
        for relation_path in support.include:
            parts = relation_path.split(".")
            current_option = None
            current_model = model

            for part in parts:
                rel = getattr(current_model, part)
                if current_option is None:
                    current_option = joinedload(rel)
                else:
                    current_option = current_option.joinedload(rel)

                if hasattr(rel, "property") and hasattr(rel.property, "mapper"):
                    current_model = rel.property.mapper.class_

            if current_option:
                stmt = stmt.options(current_option)

    if support.filters:
        if isinstance(support.filters, FilterCriterion):
            group = FilterGroup(logic=LogicOperator.AND, elements=[support.filters])
            stmt = stmt.where(_apply_filters(model, group))
        else:
            stmt = stmt.where(_apply_filters(model, support.filters))

    if support.sorting:
        for sorting in support.sorting:
            col = getattr(model, sorting.field)
            if sorting.order == SortingOrder.DESC:
                stmt = stmt.order_by(col.desc())
            else:
                stmt = stmt.order_by(col.asc())

    if support.pagination:
        stmt = stmt.offset(support.pagination.offset).limit(support.pagination.limit)

    return stmt


def apply_filters_only(
    stmt: Any, model: Any, filters: FilterGroup | FilterCriterion | None
) -> Any:
    """Apply only filter criteria to a statement for optimized counting."""
    if filters:
        if isinstance(filters, FilterCriterion):
            group = FilterGroup(logic=LogicOperator.AND, elements=[filters])
            stmt = stmt.where(_apply_filters(model, group))
        else:
            stmt = stmt.where(_apply_filters(model, filters))
    return stmt


__all__ = ["apply_filters_only", "apply_query_support"]
