"""Репозиторий сведений о транспортном средстве."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.route import Route
from app.db.models.vehicle_animation import VehicleAnimation


class VehicleInfoRepository:
    """Доступ на чтение к снимку состояния ТС и его маршруту."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_snapshot(
        self,
        device_code: str,
    ) -> tuple[VehicleAnimation, Route | None] | None:
        """Вернуть последнее состояние ТС и его маршрут.

        Из записей анимации выбирается запись с наибольшим ``key`` — она
        соответствует последнему замеру координат.
        """

        statement = (
            select(VehicleAnimation)
            .where(VehicleAnimation.device_code == device_code)
            .order_by(VehicleAnimation.key.desc())
            .limit(1)
        )
        animation = await self._session.scalar(statement)
        if animation is None:
            return None

        route = await self._session.get(Route, animation.rid)
        return animation, route
