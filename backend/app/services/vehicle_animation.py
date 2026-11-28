"""Бизнес-логика команды ``getVehiclesAnimation.php``."""

from dataclasses import dataclass

from app.db.models.vehicle_animation import VehicleAnimation
from app.repositories.vehicle_animation import VehicleAnimationRepository
from app.schemas.vehicle_animation import (
    VehicleAnimationData,
    VehicleAnimationEntity,
    VehicleAnimationPointEntity,
    VehicleAnimationsEntity,
)


@dataclass(slots=True)
class VehicleAnimationService:
    """Загружает анимации движения транспорта из репозитория."""

    _repository: VehicleAnimationRepository

    async def load(self, data: VehicleAnimationData) -> VehicleAnimationsEntity:
        """Вернуть анимации с учётом фильтров, сортировки и пагинации."""

        records = await self._repository.fetch(
            curk=data.curk,
            route_ids=data.route_ids(),
            sort=data.sort,
            skip=data.skip,
            take=data.take,
        )
        max_key = await self._repository.max_key()
        return VehicleAnimationsEntity(
            maxkey=max_key,
            anims=[self._to_entity(record) for record in records],
        )

    @staticmethod
    def _to_entity(record: VehicleAnimation) -> VehicleAnimationEntity:
        return VehicleAnimationEntity(
            key=record.key,
            big_jump=record.big_jump,
            anim_points=[
                VehicleAnimationPointEntity.model_validate(point) for point in record.anim_points
            ],
            gos_num=record.gos_num or "",
            garage_num=record.garage_num,
            nav_time=record.nav_time or "",
            lat=record.lat,
            lng=record.lng,
            speed=record.speed,
            dir=record.dir,
            rid=record.rid,
            srid=record.srid,
            rtype=record.rtype or "",
            rnum=record.rnum or "",
            state_id=record.state_id,
            low_floor=record.low_floor,
            wifi=record.wifi,
            flags=record.flags,
            device_code=record.device_code or "",
        )
