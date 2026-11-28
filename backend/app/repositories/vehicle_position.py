"""Репозиторий истории GPS-наблюдений транспорта."""

import datetime as dt

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.vehicle_position import VehiclePosition


class VehiclePositionRepository:
    """Доступ на чтение к таблице ``vehicle_positions``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        device_code: str | None = None,
        rid: int | None = None,
        rnum: str | None = None,
        since: dt.datetime | None = None,
        until: dt.datetime | None = None,
        skip: int = 0,
        take: int | None = None,
        newest_first: bool = True,
    ) -> list[VehiclePosition]:
        """Вернуть страницу GPS-наблюдений с фильтрами по периоду и транспорту."""

        statement = select(VehiclePosition)
        if device_code:
            statement = statement.where(VehiclePosition.device_code == device_code)
        if rid is not None:
            statement = statement.where(VehiclePosition.rid == rid)
        if rnum:
            statement = statement.where(VehiclePosition.rnum == rnum)
        if since is not None:
            statement = statement.where(VehiclePosition.nav_time >= since)
        if until is not None:
            statement = statement.where(VehiclePosition.nav_time <= until)

        if newest_first:
            statement = statement.order_by(
                VehiclePosition.nav_time.desc(),
                VehiclePosition.id.desc(),
            )
        else:
            statement = statement.order_by(
                VehiclePosition.nav_time.asc(),
                VehiclePosition.id.asc(),
            )

        if skip:
            statement = statement.offset(skip)
        if take is not None:
            statement = statement.limit(take)

        result = await self._session.scalars(statement)
        return list(result.all())
