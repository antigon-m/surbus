"""Репозиторий дорожных событий."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.road_event import RoadEvent, RoadEventType


class RoadEventRepository:
    """Доступ на чтение и запись к таблицам дорожных событий."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(self) -> list[RoadEvent]:
        """Вернуть дорожные события с типами и статусами."""

        statement = (
            select(RoadEvent)
            .options(
                selectinload(RoadEvent.type),
                selectinload(RoadEvent.status),
            )
            .order_by(RoadEvent.created_at.desc(), RoadEvent.id.desc())
        )
        result = await self._session.scalars(statement)
        return list(result.all())

    async def fetch_types(self) -> list[RoadEventType]:
        """Вернуть справочник типов дорожных событий."""

        statement = select(RoadEventType).order_by(
            RoadEventType.name.asc(),
            RoadEventType.id.asc(),
        )
        result = await self._session.scalars(statement)
        return list(result.all())

    async def get(self, event_id: int) -> RoadEvent | None:
        """Вернуть дорожное событие с типом и статусом."""

        statement = (
            select(RoadEvent)
            .options(
                selectinload(RoadEvent.type),
                selectinload(RoadEvent.status),
            )
            .where(RoadEvent.id == event_id)
        )
        return await self._session.scalar(statement)

    def add(self, event: RoadEvent) -> None:
        """Добавить дорожное событие в сессию."""

        self._session.add(event)

    async def flush(self) -> None:
        """Отправить накопленные изменения в БД, не завершая транзакцию."""

        await self._session.flush()

    async def commit(self) -> None:
        """Зафиксировать транзакцию."""

        await self._session.commit()
