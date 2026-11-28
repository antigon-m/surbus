"""Runtime-модели ответов внешнего портала, не сохраняемые в БД."""

from app.repositories.runtime.station_forecast import StationForecast
from app.repositories.runtime.station_schedule import StationSchedule

__all__ = [
    "StationForecast",
    "StationSchedule",
]
