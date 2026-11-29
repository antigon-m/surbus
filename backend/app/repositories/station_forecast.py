"""Репозиторий прогнозов прибытия к остановке."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.station_forecast import StationForecast


class StationForecastRepository:
    """Доступ на чтение к таблице ``station_forecasts``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        station_id: int | None = None,
        route_id: int | None = None,
    ) -> list[StationForecast]:
        """Вернуть прогнозы остановки, упорядоченные по времени прибытия."""

        statement = select(StationForecast)
        if station_id is not None:
            statement = statement.where(StationForecast.station_id == station_id)
        if route_id is not None:
            statement = statement.where(StationForecast.route_id == route_id)
        statement = statement.order_by(
            StationForecast.arrival_time_in_sec.asc(),
            StationForecast.id.asc(),
        )
        result = await self._session.scalars(statement)
        return list(result.all())
