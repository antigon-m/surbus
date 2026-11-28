"""Репозиторий расписаний остановок."""

import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.station_schedule import StationSchedule, StationSchedulesFull


class StationScheduleRepository:
    """Доступ на чтение к таблице ``station_schedules``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        station_id: int,
        route_id: int,
        date: datetime.date,
    ) -> list[StationSchedule]:
        """Вернуть расписание остановки для маршрута и даты."""

        statement = (
            select(StationSchedule)
            .where(
                StationSchedule.station_id == station_id,
                StationSchedule.route_id == route_id,
                StationSchedule.date == date,
            )
            .order_by(
                StationSchedule.time.asc(),
                StationSchedule.ord.asc(),
                StationSchedule.id.asc(),
            )
        )
        result = await self._session.scalars(statement)
        return list(result.all())

    async def fetch_full(
        self,
        *,
        station_id: int,
        route_type: str,
        route_number: str,
        date: datetime.date | None,
    ) -> StationSchedulesFull | None:
        """Вернуть сохранённое полное расписание остановки."""

        statement = select(StationSchedulesFull).where(
            StationSchedulesFull.station_id == station_id,
            StationSchedulesFull.route_type == route_type,
            StationSchedulesFull.route_number == route_number,
            StationSchedulesFull.date == date,
        )
        statement = statement.order_by(StationSchedulesFull.id.desc()).limit(1)
        return await self._session.scalar(statement)
