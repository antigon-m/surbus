"""Бизнес-логика команд ``getRoutes.php`` и ``getRouteById.php``."""

from dataclasses import dataclass

from app.db.models.route import Route, RouteStation
from app.repositories.route import RouteRepository
from app.schemas.route import (
    RouteByIdData,
    RouteByIdEntity,
    RouteEntity,
    RoutePointEntity,
    RoutesData,
    RouteStationEntity,
    RouteSubrouteEntity,
)


@dataclass(slots=True)
class RouteService:
    """Загружает маршруты из репозитория."""

    _repository: RouteRepository

    async def load(self, data: RoutesData) -> list[RouteEntity]:
        routes = await self._repository.fetch(
            q=data.q,
            sort=data.sort,
            skip=data.skip,
            take=data.take,
        )
        return [RouteEntity.model_validate(route) for route in routes]

    async def load_by_id(self, data: RouteByIdData) -> list[RouteByIdEntity]:
        routes = await self._repository.fetch_detailed(route_id=data.id)
        return [_to_entity(route) for route in routes]


def _to_station_entity(route_station: RouteStation) -> RouteStationEntity:
    """Собрать остановку подмаршрута из ассоциации и самой остановки."""

    station = route_station.station
    return RouteStationEntity(
        id=route_station.id,
        station_id=station.id,
        name=station.name,
        position_latitude=station.position_latitude,
        position_longitude=station.position_longitude,
        direction_to=station.direction_to,
        direction=route_station.direction,
    )


def _to_entity(route: Route) -> RouteByIdEntity:
    """Преобразовать маршрут с подмаршрутами в ответ команды."""

    return RouteByIdEntity(
        id=route.id,
        name=route.name,
        short_name=route.short_name,
        number=route.number,
        from_station=route.from_station,
        to_station=route.to_station,
        type=route.type,
        subroutes=[
            RouteSubrouteEntity(
                id=subroute.id,
                name=subroute.name,
                points=[
                    RoutePointEntity(lat=point.lat, lng=point.lng) for point in subroute.points
                ],
                stations=[
                    _to_station_entity(route_station) for route_station in subroute.route_stations
                ],
            )
            for subroute in route.subroutes
        ],
        company_name=route.company_name,
        price=route.price,
    )
