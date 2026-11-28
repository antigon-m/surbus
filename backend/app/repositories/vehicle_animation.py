"""Репозиторий анимаций движения транспорта."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.vehicle_animation import VehicleAnimation
from app.schemas.vehicle_animation import (
    VehicleAnimationSortCondition,
    VehicleAnimationSortField,
)

_COLUMNS: dict[VehicleAnimationSortField, Any] = {
    VehicleAnimationSortField.KEY: VehicleAnimation.key,
    VehicleAnimationSortField.NAV_TIME: VehicleAnimation.nav_time,
    VehicleAnimationSortField.LAT: VehicleAnimation.lat,
    VehicleAnimationSortField.LNG: VehicleAnimation.lng,
    VehicleAnimationSortField.SPEED: VehicleAnimation.speed,
    VehicleAnimationSortField.DIR: VehicleAnimation.dir,
    VehicleAnimationSortField.RID: VehicleAnimation.rid,
    VehicleAnimationSortField.SRID: VehicleAnimation.srid,
    VehicleAnimationSortField.STATE_ID: VehicleAnimation.state_id,
    VehicleAnimationSortField.GOS_NUM: VehicleAnimation.gos_num,
    VehicleAnimationSortField.RNUM: VehicleAnimation.rnum,
    VehicleAnimationSortField.RTYPE: VehicleAnimation.rtype,
    VehicleAnimationSortField.DEVICE_CODE: VehicleAnimation.device_code,
    VehicleAnimationSortField.FLAGS: VehicleAnimation.flags,
}


def _sort_expression(condition: VehicleAnimationSortCondition) -> Any:
    column = _COLUMNS[condition.field_name]
    if condition.is_desc:
        return column.desc()
    return column.asc()


class VehicleAnimationRepository:
    """Доступ на чтение к таблице ``vehicle_animations``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch(
        self,
        *,
        curk: int | None = None,
        route_ids: Sequence[int] = (),
        sort: Sequence[VehicleAnimationSortCondition] = (),
        skip: int = 0,
        take: int | None = None,
    ) -> list[VehicleAnimation]:
        """Вернуть страницу анимаций с фильтрами и сортировкой."""

        statement = select(VehicleAnimation)
        if curk is not None:
            statement = statement.where(VehicleAnimation.key > curk)
        if route_ids:
            statement = statement.where(VehicleAnimation.rid.in_(route_ids))

        order_by = [_sort_expression(item) for item in sort]
        if not any(item.field_name is VehicleAnimationSortField.KEY for item in sort):
            order_by.append(VehicleAnimation.key.asc())
        statement = statement.order_by(*order_by)

        if skip:
            statement = statement.offset(skip)
        if take is not None:
            statement = statement.limit(take)

        result = await self._session.scalars(statement)
        return list(result.all())

    async def max_key(self) -> int:
        """Вернуть наибольший номер анимации в таблице."""

        value = await self._session.scalar(select(func.max(VehicleAnimation.key)))
        return int(value) if value is not None else 0
