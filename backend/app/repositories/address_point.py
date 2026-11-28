"""Репозиторий поиска адресных точек."""

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.geo import BoundingBox
from app.db.models.address_point import AddressPoint


class AddressPointRepository:
    """Доступ на чтение к таблице ``address_points``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_within_box(self, box: BoundingBox, *, limit: int) -> list[AddressPoint]:
        """Вернуть адресные точки внутри ограничивающего прямоугольника.

        Результат — неупорядоченный список кандидатов; вызывающая сторона
        выбирает ближайшую точку по точному расстоянию по большой окружности.
        """

        longitude_filter = or_(
            *[
                AddressPoint.lng.between(lng_min, lng_max)
                for lng_min, lng_max in box.longitude_ranges
            ]
        )
        statement = (
            select(AddressPoint)
            .where(
                AddressPoint.lat.between(box.lat_min, box.lat_max),
                longitude_filter,
            )
            .order_by(AddressPoint.id.asc())
            .limit(limit)
        )
        result = await self._session.scalars(statement)
        return list(result.all())
