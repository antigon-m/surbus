"""Бизнес-логика команды ``getStationSchedules.php``."""

from dataclasses import dataclass

from app.repositories.station_schedule import StationScheduleRepository
from app.schemas.station_schedule import (
    StationScheduleEntity,
    StationSchedulesData,
    StationSchedulesFullData,
    StationSchedulesFullEntity,
)


@dataclass(slots=True)
class StationScheduleService:
    """Загружает расписание остановки из репозитория."""

    _repository: StationScheduleRepository

    async def load(self, data: StationSchedulesData) -> list[StationScheduleEntity]:
        schedules = await self._repository.fetch(
            station_id=data.sid,
            route_id=data.rid,
            date=data.date,
        )
        return [StationScheduleEntity.model_validate(item) for item in schedules]

    async def load_full(self, data: StationSchedulesFullData) -> StationSchedulesFullEntity:
        """Вернуть полное расписание остановки.

        Если сохранённого расписания нет, возвращается пустая структура с
        интервальным представлением.
        """

        record = await self._repository.fetch_full(
            station_id=data.sid,
            route_type=data.rtype,
            route_number=data.rnum,
            date=data.date,
        )
        payload = (
            record.payload
            if record is not None
            else {"type": "byIntervals", "points": [], "intervals": []}
        )
        return StationSchedulesFullEntity.model_validate(payload)
