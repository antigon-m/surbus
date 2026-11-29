"""Бизнес-логика команд ``getRoutes.php`` и ``getRouteById.php``."""

from dataclasses import dataclass

from app.core.config import settings
from app.repositories.route import RouteGeometryRows, RouteRepository
from app.schemas.route import (
    RouteByIdData,
    RouteByIdEntity,
    RouteEntity,
    RoutePointEntity,
    RoutesData,
    RouteStationEntity,
    RouteSubrouteEntity,
)
from app.services.analytics_cache import TTLCache

# Полная геометрия маршрутов меняется вместе со справочником портала, то есть
# редко. Держим собранный ответ в памяти, чтобы повторные запросы панели и
# карты не пересобирали десятки тысяч точек и остановок заново.
_GEOMETRY_CACHE_KEY = "all"
_geometry_cache: TTLCache[str, list[RouteByIdEntity]] = TTLCache(max_items=2)


def clear_geometry_cache() -> None:
    """Сбросить кэш геометрии маршрутов."""

    _geometry_cache.clear()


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
        return [RouteByIdEntity.model_validate(route) for route in routes]

    async def load_geometry(self) -> list[RouteByIdEntity]:
        """Вернуть все маршруты с геометрией одним запросом.

        Фронтенду для схемы движения и статистики нужны подмаршруты всех
        маршрутов сразу. Один пакетный ответ дешевле десятков запросов
        ``/routes/{id}``: геометрия читается плоскими срезами колонок и
        собирается без ORM-объектов, а готовый ответ кэшируется.
        """

        cached = _geometry_cache.get(_GEOMETRY_CACHE_KEY)
        if cached is not None:
            return cached

        rows = await self._repository.fetch_geometry()
        entities = self._assemble(rows)
        _geometry_cache.put(
            _GEOMETRY_CACHE_KEY,
            entities,
            settings.ROUTE_GEOMETRY_CACHE_TTL_S,
        )
        return entities

    @staticmethod
    def _assemble(rows: RouteGeometryRows) -> list[RouteByIdEntity]:
        """Собрать подробные маршруты из плоских срезов колонок.

        Порядок точек и остановок сохраняется: запросы репозитория уже
        отсортированы по ``subroute_id`` и ``id``.
        """

        points_by_subroute: dict[int, list[RoutePointEntity]] = {}
        for point in rows.points:
            points_by_subroute.setdefault(point.subroute_id, []).append(
                RoutePointEntity(lat=point.lat, lng=point.lng)
            )

        stations_by_subroute: dict[int, list[RouteStationEntity]] = {}
        for station in rows.stations:
            stations_by_subroute.setdefault(station.subroute_id, []).append(
                RouteStationEntity(
                    id=station.id,
                    name=station.name,
                    description=station.description,
                    lat=station.lat,
                    lng=station.lng,
                    direction=station.direction,
                )
            )

        subroutes_by_route: dict[int, list[RouteSubrouteEntity]] = {}
        for subroute in rows.subroutes:
            subroutes_by_route.setdefault(subroute.route_id, []).append(
                RouteSubrouteEntity(
                    id=subroute.id,
                    name=subroute.name,
                    points=points_by_subroute.get(subroute.id, []),
                    stations=stations_by_subroute.get(subroute.id, []),
                )
            )

        return [
            RouteByIdEntity(
                id=route.id,
                name=route.name,
                short_name=route.short_name,
                number=route.number,
                from_station=route.from_station,
                to_station=route.to_station,
                type=route.type,
                subroutes=subroutes_by_route.get(route.id, []),
                company_name=route.company_name,
                price=route.price,
            )
            for route in rows.routes
        ]
