"""Бизнес-логика команды ``getStationSchedules.php``."""

from dataclasses import dataclass

from app.repositories.station_schedule import StationScheduleRepository
from app.schemas.station_schedule import (
    StationScheduleEntity,
    StationSchedulesData,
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
