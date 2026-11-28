"""Репозиторий маршрутов."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.route import Route, RouteSubroute
from app.schemas.route import RouteSortCondition, RouteSortField

_COLUMNS: dict[RouteSortField, Any] = {
    RouteSortField.ID: Route.id,
    RouteSortField.NAME: Route.name,
    RouteSortField.NUMBER: Route.number,
    RouteSortField.ROUTE_TYPE_ID: Route.route_type_id,
    RouteSortField.SHORT_NAME: Route.short_name,
    RouteSortField.FROM_STATION: Route.from_station,
    RouteSortField.TO_STATION: Route.to_station,
    RouteSortField.COMPANY_NAME: Route.company_name,
    RouteSortField.PRICE: Route.price,
}


def _escape_like(value: str) -> str:
    """Экранировать спецсимволы LIKE, чтобы ввод сравнивался буквально."""

    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _search_expression(query: str) -> ColumnElement[bool]:
    """Собрать условие поиска по названию и конечным остановкам."""

    pattern = f"%{_escape_like(query)}%"
    return or_(
        Route.name.ilike(pattern, escape="\\"),
        Route.short_name.ilike(pattern, escape="\\"),
        Route.from_station.ilike(pattern, escape="\\"),
        Route.to_station.ilike(pattern, escape="\\"),
    )


def _sort_expression(condition: RouteSortCondition) -> Any:
    column = _COLUMNS[condition.field_name]
    if condition.is_desc:
        return column.desc()
    return column.asc()


class RouteRepository:
    """Доступ на чтение к таблице ``routes``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        q: str | None = None,
        sort: Sequence[RouteSortCondition] = (),
        skip: int = 0,
        take: int | None = None,
    ) -> list[Route]:
        """Вернуть страницу маршрутов с поиском и сортировкой."""

        statement = select(Route)
        if q:
            statement = statement.where(_search_expression(q))

        order_by = [_sort_expression(item) for item in sort]
        if not any(item.field_name is RouteSortField.ID for item in sort):
            order_by.append(Route.id.asc())
        statement = statement.order_by(*order_by)

        if skip:
            statement = statement.offset(skip)
        if take is not None:
            statement = statement.limit(take)

        result = await self._session.scalars(statement)
        return list(result.all())

    async def fetch_detailed(self, *, route_id: str | None = None) -> list[Route]:
        """Вернуть маршруты с подмаршрутами, точками и остановками."""

        statement = (
            select(Route)
            .options(
                selectinload(Route.subroutes).selectinload(RouteSubroute.points),
                selectinload(Route.subroutes).selectinload(RouteSubroute.stations),
            )
            .order_by(Route.id.asc())
        )
        if route_id is not None:
            statement = statement.where(Route.id == route_id)

        result = await self._session.scalars(statement)
        return list(result.all())
