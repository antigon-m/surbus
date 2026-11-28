"""Бизнес-логика команды ``getVehicleForecasts.php``."""

from dataclasses import dataclass

from app.repositories.vehicle_forecast import VehicleForecastRepository
from app.schemas.vehicle_forecast import (
    VehicleForecastEntity,
    VehicleForecastsData,
)


@dataclass(slots=True)
class VehicleForecastService:
    """Загружает прогнозы по транспортному средству из репозитория."""

    _repository: VehicleForecastRepository

    async def load(self, data: VehicleForecastsData) -> list[VehicleForecastEntity]:
        forecasts = await self._repository.fetch(device_code=data.device_code)
        return [VehicleForecastEntity.model_validate(item) for item in forecasts]
