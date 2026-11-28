"""Репозиторий чтения данных для статистики движения.

Статистика рассчитывается по накопленной истории GPS-наблюдений и
справочной геометрии маршрутов. Репозиторий отдаёт из базы только нужные
колонки в виде компактных именованных кортежей: сервисный слой не работает
с ORM-объектами и не тянет лишние поля.
"""

import datetime as dt
from collections.abc import Sequence
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reference_schedule import DayType, ReferenceSchedule, TripVariant
from app.db.models.route import Route, RouteStation
from app.db.models.station import Station
from app.db.models.vehicle_position import VehiclePosition


class PositionRow(NamedTuple):
    """GPS-метка, пригодная для расчёта статистики."""

    device_code: str
    rid: int
    srid: int
    nav_time: dt.datetime
    lat: float
    lng: float
    speed: int
    big_jump: bool


class StationRow(NamedTuple):
    """Справочная остановка."""

    id: int
    name: str
    description: str | None
    lat: float
    lng: float


class RouteStationRow(NamedTuple):
    """Остановка подмаршрута: используется как геометрия геозон."""

    subroute_id: int
    name: str
    description: str | None
    lat: float
    lng: float


class RouteRow(NamedTuple):
    """Сведения о маршруте, нужные для группировки по перевозчикам."""

    id: int
    number: str
    company_name: str | None


class ScheduleRow(NamedTuple):
    """Плановое время прохождения остановки в эталонном расписании."""

    route_id: int
    station_id: int
    day_type: str
    minutes: int


class AnalyticsRepository:
    """Доступ на чтение к истории GPS и справочникам геометрии."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fetch_positions(
        self,
        *,
        since: dt.datetime,
        until: dt.datetime,
        route_id: int | None = None,
        route_ids: Sequence[int] | None = None,
        limit: int,
    ) -> tuple[list[PositionRow], bool]:
        """Вернуть GPS-метки периода и признак отсечения по лимиту.

        Запрос возвращает на одну строку больше лимита, чтобы вызывающая
        сторона могла отличить «ровно лимит» от «данных больше лимита».
        """

        statement = (
            select(
                VehiclePosition.device_code,
                VehiclePosition.rid,
                VehiclePosition.srid,
                VehiclePosition.nav_time,
                VehiclePosition.lat,
                VehiclePosition.lng,
                VehiclePosition.speed,
                VehiclePosition.big_jump,
            )
            .where(
                VehiclePosition.nav_time >= since,
                VehiclePosition.nav_time < until,
                VehiclePosition.lat != 0,
                VehiclePosition.lng != 0,
            )
            .order_by(
                VehiclePosition.device_code.asc(),
                VehiclePosition.nav_time.asc(),
                VehiclePosition.id.asc(),
            )
            .limit(limit + 1)
        )
        if route_id is not None:
            statement = statement.where(VehiclePosition.rid == route_id)
        if route_ids is not None:
            statement = statement.where(VehiclePosition.rid.in_(route_ids))

        rows = [PositionRow(*row) for row in await self._session.execute(statement)]
        truncated = len(rows) > limit
        return rows[:limit], truncated

    async def fetch_stations(self) -> list[StationRow]:
        """Вернуть справочник остановок для сопоставления с подмаршрутами."""

        statement = select(
            Station.id,
            Station.name,
            Station.description,
            Station.lat,
            Station.lng,
        ).order_by(Station.id.asc())
        return [StationRow(*row) for row in await self._session.execute(statement)]

    async def fetch_route_stations(
        self,
        subroute_ids: Sequence[int],
    ) -> list[RouteStationRow]:
        """Вернуть остановки указанных подмаршрутов в порядке следования.

        Порядок задаётся первичным ключом ``route_stations.id``: синхронизация
        вставляет остановки в том же порядке, в котором их отдаёт портал.
        """

        if not subroute_ids:
            return []
        statement = (
            select(
                RouteStation.subroute_id,
                RouteStation.name,
                RouteStation.description,
                RouteStation.lat,
                RouteStation.lng,
            )
            .where(RouteStation.subroute_id.in_(subroute_ids))
            .order_by(RouteStation.subroute_id.asc(), RouteStation.id.asc())
        )
        return [RouteStationRow(*row) for row in await self._session.execute(statement)]

    async def fetch_routes(self) -> list[RouteRow]:
        """Вернуть маршруты с перевозчиком для рейтинга перевозчиков."""

        statement = select(
            Route.id,
            Route.number,
            Route.company_name,
        ).order_by(Route.id.asc())
        return [RouteRow(*row) for row in await self._session.execute(statement)]

    async def fetch_schedules(self, route_ids: Sequence[int]) -> list[ScheduleRow]:
        """Вернуть плановые времена эталонных расписаний указанных маршрутов.

        Время расписания хранится как ``datetime``: сервису нужны только часы
        и минуты, поэтому они сводятся к минутам от начала суток.
        """

        if not route_ids:
            return []
        statement = (
            select(
                TripVariant.route_id,
                ReferenceSchedule.station_id,
                DayType.name,
                ReferenceSchedule.time,
            )
            .select_from(ReferenceSchedule)
            .join(TripVariant, ReferenceSchedule.trip_id == TripVariant.id)
            .join(DayType, TripVariant.day_type_id == DayType.id)
            .where(TripVariant.route_id.in_(route_ids))
        )
        rows = await self._session.execute(statement)
        return [
            ScheduleRow(
                route_id=int(route_id),
                station_id=int(station_id),
                day_type=str(day_type),
                minutes=time.hour * 60 + time.minute,
            )
            for route_id, station_id, day_type, time in rows
        ]
