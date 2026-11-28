"""Бизнес-логика команды ``getStations.php``."""

from dataclasses import dataclass

from app.repositories.station import StationRepository
from app.schemas.station import StationEntity, StationsData


@dataclass(slots=True)
class StationService:
    """Загружает остановки из репозитория."""

    _repository: StationRepository

    async def load(self, data: StationsData) -> list[StationEntity]:
        """Вернуть остановки с поиском и постраничной выдачей."""

        stations = await self._repository.fetch(
            q=data.q,
            skip=data.skip,
            take=data.take,
        )
        return [StationEntity.model_validate(station) for station in stations]
