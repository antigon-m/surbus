"""Бизнес-логика команд ``getRoutes.php`` и ``getRouteById.php``."""

from dataclasses import dataclass

from app.repositories.route import RouteRepository
from app.schemas.route import (
    RouteByIdData,
    RouteByIdEntity,
    RouteEntity,
    RoutesData,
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
        return [RouteByIdEntity.model_validate(route) for route in routes]
