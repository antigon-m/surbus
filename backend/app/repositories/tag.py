"""Репозиторий тэгов."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.tag import Tag


class TagRepository:
    """Доступ на чтение к таблице ``tags``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(self, *, for_entity_type_id: int | None = None) -> list[Tag]:
        """Вернуть тэги, при необходимости отфильтрованные по типу сущности."""

        statement = select(Tag).order_by(Tag.id.asc())
        if for_entity_type_id is not None:
            statement = statement.where(Tag.for_entity_type_id == for_entity_type_id)

        result = await self._session.scalars(statement)
        return list(result.all())
