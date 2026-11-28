"""Репозиторий маршрутов, проходящих через остановку."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.route import Route, RouteStation, RouteSubroute


class StationRouteRepository:
    """Доступ на чтение к маршрутам остановки.

    Маршруты находятся по цепочке ``Route <- RouteSubroute <- RouteStation``.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(self, *, station_id: int) -> list[Route]:
        """Вернуть маршруты указанной остановки, упорядоченные по ``id``."""

        statement = (
            select(Route)
            .join(RouteSubroute, RouteSubroute.route_id == Route.id)
            .join(RouteStation, RouteStation.subroute_id == RouteSubroute.id)
            .where(RouteStation.station_id == station_id)
            .distinct()
            .order_by(Route.id.asc())
        )
        result = await self._session.scalars(statement)
        return list(result.all())
