"""Репозиторий запросов к системным окнам."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.system_window import SystemWindow
from app.schemas.system_window import (
    FilterCondition,
    FilterOperator,
    SortCondition,
    SortDirection,
    SystemWindowField,
)

_COLUMNS: dict[SystemWindowField, Any] = {
    SystemWindowField.ID: SystemWindow.id,
    SystemWindowField.NAME: SystemWindow.name,
    SystemWindowField.ICON: SystemWindow.icon,
    SystemWindowField.URL: SystemWindow.url,
}

_STRING_FIELDS = frozenset({SystemWindowField.NAME, SystemWindowField.ICON, SystemWindowField.URL})


def _escape_like(value: str) -> str:
    """Экранировать спецсимволы LIKE, чтобы ввод сравнивался буквально."""

    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filter_expression(condition: FilterCondition) -> ColumnElement[bool]:
    column = _COLUMNS[condition.field]
    value = condition.value
    operator = condition.operator

    if operator is FilterOperator.EQ:
        return column == value
    if operator is FilterOperator.NE:
        return column != value
    if operator is FilterOperator.IN:
        return column.in_(value)

    if operator in {
        FilterOperator.CONTAINS,
        FilterOperator.STARTSWITH,
        FilterOperator.ENDSWITH,
    }:
        if condition.field not in _STRING_FIELDS:
            raise ValueError(f"operator {operator!r} requires a string field")
        text = _escape_like(str(value))
        if operator is FilterOperator.CONTAINS:
            return column.ilike(f"%{text}%", escape="\\")
        if operator is FilterOperator.STARTSWITH:
            return column.ilike(f"{text}%", escape="\\")
        return column.ilike(f"%{text}", escape="\\")

    if operator is FilterOperator.GT:
        return column > value
    if operator is FilterOperator.GTE:
        return column >= value
    if operator is FilterOperator.LT:
        return column < value
    if operator is FilterOperator.LTE:
        return column <= value

    raise ValueError(f"unsupported filter operator: {operator!r}")


def _sort_expression(condition: SortCondition) -> Any:
    column = _COLUMNS[condition.field]
    if condition.direction is SortDirection.DESC:
        return column.desc()
    return column.asc()


class SystemWindowRepository:
    """Доступ на чтение к таблице ``system_windows``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        filters: Sequence[FilterCondition] = (),
        sort: Sequence[SortCondition] = (),
        skip: int = 0,
        take: int | None = None,
        require_total_count: bool = False,
    ) -> tuple[list[SystemWindow], int | None]:
        """Вернуть страницу окон и, при необходимости, общее число записей."""

        expressions = [_filter_expression(item) for item in filters]

        statement = select(SystemWindow)
        if expressions:
            statement = statement.where(*expressions)

        order_by = [_sort_expression(item) for item in sort]
        if not any(item.field is SystemWindowField.ID for item in sort):
            order_by.append(SystemWindow.id.asc())
        statement = statement.order_by(*order_by)

        if skip:
            statement = statement.offset(skip)
        if take is not None:
            statement = statement.limit(take)

        result = await self._session.scalars(statement)
        windows = list(result.all())

        total_count: int | None = None
        if require_total_count:
            count_statement = select(func.count()).select_from(SystemWindow)
            if expressions:
                count_statement = count_statement.where(*expressions)
            total_count = int(await self._session.scalar(count_statement) or 0)

        return windows, total_count
