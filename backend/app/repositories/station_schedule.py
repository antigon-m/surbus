"""Репозиторий расписаний остановок."""

import datetime

from app.repositories.runtime.station_schedule import StationSchedule


class StationScheduleRepository:
    """Доступ на чтение к расписанию остановки.

    Расписание — runtime-данные внешнего портала: репозиторий не обращается к
    БД.
    """

    async def fetch(
        self,
        *,
        station_id: int,
        route_id: int,
        date: datetime.date,
    ) -> list[StationSchedule]:
        """Вернуть расписание остановки для маршрута и даты."""

        return []
