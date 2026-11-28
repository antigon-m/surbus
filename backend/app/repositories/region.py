"""Репозиторий регионов."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.region import Region


class RegionRepository:
    """Доступ на чтение к таблице ``regions``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(self) -> list[Region]:
        """Вернуть все регионы, упорядоченные по идентификатору."""

        statement = select(Region).order_by(Region.id.asc())
        result = await self._session.scalars(statement)
        return list(result.all())
