"""Бизнес-логика истории GPS-наблюдений транспорта."""

from dataclasses import dataclass

from app.repositories.vehicle_position import VehiclePositionRepository
from app.schemas.vehicle_position import (
    VehiclePositionEntity,
    VehiclePositionOrder,
    VehiclePositionsData,
)


@dataclass(slots=True)
class VehiclePositionService:
    """Возвращает историю GPS-наблюдений из репозитория."""

    _repository: VehiclePositionRepository

    async def load(self, data: VehiclePositionsData) -> list[VehiclePositionEntity]:
        """Вернуть наблюдения с учётом фильтров и постраничной выдачи."""

        records = await self._repository.fetch(
            device_code=data.device_code,
            rid=data.rid,
            rnum=data.rnum,
            since=data.since,
            until=data.until,
            skip=data.skip,
            take=data.take,
            newest_first=data.order is VehiclePositionOrder.DESC,
        )
        return [VehiclePositionEntity.model_validate(record) for record in records]
