"""Репозиторий новостей."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.news import News


def _escape_like(value: str) -> str:
    """Экранировать спецсимволы LIKE, чтобы ввод сравнивался буквально."""

    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _search_expression(query: str) -> ColumnElement[bool]:
    """Собрать условие поиска по заголовку и содержанию новости."""

    pattern = f"%{_escape_like(query)}%"
    return or_(
        News.title.ilike(pattern, escape="\\"),
        News.content_html.ilike(pattern, escape="\\"),
    )


class NewsRepository:
    """Доступ на чтение к таблице ``news``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        q: str | None = None,
        created_on: date | None = None,
        skip: int = 0,
        take: int | None = None,
    ) -> list[News]:
        """Вернуть страницу новостей с тэгами.

        ``created_on`` ограничивает выдачу одним днём (UTC) по времени начала
        показа.
        """

        statement = (
            select(News)
            .options(selectinload(News.tags))
            .order_by(News.start_show_time_utc.desc(), News.id.desc())
        )
        if q:
            statement = statement.where(_search_expression(q))
        if created_on is not None:
            start = datetime.combine(created_on, time.min, tzinfo=UTC)
            statement = statement.where(
                News.start_show_time_utc >= start,
                News.start_show_time_utc < start + timedelta(days=1),
            )

        if skip:
            statement = statement.offset(skip)
        if take is not None:
            statement = statement.limit(take)

        result = await self._session.scalars(statement)
        return list(result.all())

    async def get(self, news_id: int) -> News | None:
        """Вернуть новость с тэгами по идентификатору."""

        statement = select(News).options(selectinload(News.tags)).where(News.id == news_id)
        return await self._session.scalar(statement)
