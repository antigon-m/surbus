"""Бизнес-логика команды ``getStationForecasts.php``."""

from dataclasses import dataclass

from app.repositories.station_forecast import StationForecastRepository
from app.schemas.station_forecast import (
    StationForecastEntity,
    StationForecastsData,
)


@dataclass(slots=True)
class StationForecastService:
    """Загружает прогнозы по остановке из репозитория."""

    _repository: StationForecastRepository

    async def load(self, data: StationForecastsData) -> list[StationForecastEntity]:
        forecasts = await self._repository.fetch(station_id=data.sid)
        return [StationForecastEntity.model_validate(item) for item in forecasts]
