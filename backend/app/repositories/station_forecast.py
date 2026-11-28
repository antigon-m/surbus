"""Репозиторий прогнозов прибытия к остановке."""

from app.repositories.runtime.station_forecast import StationForecast


class StationForecastRepository:
    """Доступ на чтение к прогнозам остановки.

    Прогнозы — runtime-данные внешнего портала: репозиторий не обращается к БД.
    """

    async def fetch(self, *, station_id: int | None = None) -> list[StationForecast]:
        """Вернуть прогнозы остановки, упорядоченные по времени прибытия."""

        return []
