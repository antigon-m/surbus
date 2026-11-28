"""Репозиторий прогнозов по транспортному средству."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.vehicle_forecast import VehicleForecast


class VehicleForecastRepository:
    """Доступ на чтение к таблице ``vehicle_forecasts``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(self, *, device_code: str | None = None) -> list[VehicleForecast]:
        """Вернуть прогнозы устройства, упорядоченные по времени прибытия."""

        statement = select(VehicleForecast)
        if device_code is not None:
            statement = statement.where(VehicleForecast.device_code == device_code)
        statement = statement.order_by(
            VehicleForecast.arrt.asc(),
            VehicleForecast.id.asc(),
        )
        result = await self._session.scalars(statement)
        return list(result.all())
