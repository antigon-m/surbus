"""Бизнес-логика команды ``getRegions.php``."""

from dataclasses import dataclass

from app.repositories.region import RegionRepository
from app.schemas.region import RegionEntity


@dataclass(slots=True)
class RegionService:
    """Загружает регионы из репозитория."""

    _repository: RegionRepository

    async def load(self) -> list[RegionEntity]:
        """Вернуть все регионы."""

        regions = await self._repository.fetch()
        return [RegionEntity.model_validate(region) for region in regions]
