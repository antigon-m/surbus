"""Репозиторий расписаний остановок."""

import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.station_schedule import StationSchedule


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
