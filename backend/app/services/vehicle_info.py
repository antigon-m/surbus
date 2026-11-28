"""Бизнес-логика команды ``getVehicleInfo.php``."""

from dataclasses import dataclass

from app.db.models.route import Route
from app.db.models.vehicle_animation import VehicleAnimation
from app.repositories.vehicle_info import VehicleInfoRepository
from app.schemas.vehicle_info import (
    VehicleInfoData,
    VehicleInfoEntity,
    VehicleRouteEntity,
)


@dataclass(slots=True)
class VehicleInfoService:
    """Собирает карточку ТС из снимка анимации и справочника маршрутов."""

    _repository: VehicleInfoRepository

    async def get(self, data: VehicleInfoData) -> VehicleInfoEntity | None:
        """Вернуть сведения о ТС или ``None``, если ТС не найдено."""

        snapshot = await self._repository.get_snapshot(data.device_code)
        if snapshot is None:
            return None

        animation, route = snapshot
        return self._to_entity(animation, route)

    @staticmethod
    def _to_entity(
        animation: VehicleAnimation,
        route: Route | None,
    ) -> VehicleInfoEntity:
        return VehicleInfoEntity(
            device_code=animation.device_code or "",
            gos_num=animation.gos_num or "",
            garage_num=animation.garage_num,
            rid=animation.rid,
            srid=animation.srid,
            rtype=animation.rtype or "",
            rnum=animation.rnum or "",
            state_id=animation.state_id,
            low_floor=animation.low_floor,
            wifi=animation.wifi,
            nav_time=animation.nav_time or "",
            lat=animation.lat,
            lng=animation.lng,
            speed=animation.speed,
            dir=animation.dir,
            route=(
                VehicleRouteEntity(
                    id=route.id,
                    name=route.name,
                    short_name=route.short_name,
                    number=route.number,
                    type=route.type,
                    from_station=route.from_station,
                    to_station=route.to_station,
                )
                if route is not None
                else None
            ),
        )
