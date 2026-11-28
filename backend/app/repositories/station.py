"""Репозиторий остановок."""

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.station import Station


def _escape_like(value: str) -> str:
    """Экранировать спецсимволы LIKE, чтобы ввод сравнивался буквально."""

    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _search_expression(query: str) -> ColumnElement[bool]:
    """Собрать условие поиска по названию, описанию и адресу остановки."""

    pattern = f"%{_escape_like(query)}%"
    return or_(
        Station.name.ilike(pattern, escape="\\"),
        Station.short_name.ilike(pattern, escape="\\"),
        Station.description.ilike(pattern, escape="\\"),
        Station.address.ilike(pattern, escape="\\"),
    )


class StationRepository:
    """Доступ на чтение к таблице ``stations``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        q: str | None = None,
        skip: int = 0,
        take: int | None = None,
    ) -> list[Station]:
        """Вернуть страницу остановок с поиском по строке."""

        statement = select(Station)
        if q:
            statement = statement.where(_search_expression(q))
        statement = statement.order_by(Station.id.asc())

        if skip:
            statement = statement.offset(skip)
        if take is not None:
            statement = statement.limit(take)

        result = await self._session.scalars(statement)
        return list(result.all())
