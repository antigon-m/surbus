"""Бизнес-логика команды ``getStationRoutes.php``."""

from dataclasses import dataclass

from app.repositories.station_route import StationRouteRepository
from app.schemas.station_route import StationRouteEntity, StationRoutesData


@dataclass(slots=True)
class StationRouteService:
    """Загружает маршруты остановки из репозитория."""

    _repository: StationRouteRepository

    async def load(self, data: StationRoutesData) -> list[StationRouteEntity]:
        routes = await self._repository.fetch(station_id=data.sid)
        return [StationRouteEntity.model_validate(route) for route in routes]
