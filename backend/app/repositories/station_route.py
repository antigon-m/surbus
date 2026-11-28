"""Репозиторий маршрутов, проходящих через остановку."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.route import Route, StationRoute


class StationRouteRepository:
    """Доступ на чтение к связи ``station_routes`` и таблице ``routes``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(self, *, station_id: int) -> list[Route]:
        """Вернуть маршруты указанной остановки, упорядоченные по ``id``."""

        statement = (
            select(Route)
            .join(StationRoute, StationRoute.route_id == Route.id)
            .where(StationRoute.station_id == station_id)
            .order_by(Route.id.asc())
        )
        result = await self._session.scalars(statement)
        return list(result.all())
