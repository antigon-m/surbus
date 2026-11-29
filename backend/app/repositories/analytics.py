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

from app.db.models.reference_schedule import ReferenceSchedule, ScheduleVariant
from app.db.models.route import Route, RoutePoint, RouteStation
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


class RoutePointRow(NamedTuple):
    """Точка полилинии подмаршрута в порядке следования."""

    subroute_id: int
    lat: float
    lng: float


class RouteRow(NamedTuple):
    """Сведения о маршруте для группировки и подписей выгрузки."""

    id: int
    number: str
    name: str
    company_name: str | None


class ScheduleRow(NamedTuple):
    """Плановое время прохождения остановки в эталонном расписании."""

    route_id: int
    station_id: int
    trip_id: int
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

    async def fetch_route_points(
        self,
        subroute_ids: Sequence[int],
    ) -> list[RoutePointRow]:
        """Вернуть точки полилиний подмаршрутов в порядке следования.

        Порядок задаётся первичным ключом ``route_points.id``: синхронизация
        вставляет точки в том же порядке, в котором их отдаёт портал, поэтому
        соседние строки образуют сегменты линии маршрута.
        """

        if not subroute_ids:
            return []
        statement = (
            select(RoutePoint.subroute_id, RoutePoint.lat, RoutePoint.lng)
            .where(RoutePoint.subroute_id.in_(subroute_ids))
            .order_by(RoutePoint.subroute_id.asc(), RoutePoint.id.asc())
        )
        return [RoutePointRow(*row) for row in await self._session.execute(statement)]

    async def fetch_routes(self) -> list[RouteRow]:
        """Вернуть маршруты с перевозчиком для рейтинга перевозчиков."""

        statement = select(
            Route.id,
            Route.number,
            Route.name,
            Route.company_name,
        ).order_by(Route.id.asc())
        return [RouteRow(*row) for row in await self._session.execute(statement)]

    async def fetch_schedules(self, route_ids: Sequence[int]) -> list[ScheduleRow]:
        """Вернуть плановые времена эталонных расписаний указанных маршрутов.

        Один вариант может действовать в несколько типов дней, поэтому строка
        расписания разворачивается в ``weekdays`` и/или ``weekends``.
        """

        if not route_ids:
            return []
        statement = (
            select(
                ScheduleVariant.route_id,
                ReferenceSchedule.station_id,
                ReferenceSchedule.trip_id,
                ScheduleVariant.is_for_labor_days,
                ScheduleVariant.is_for_saturdays,
                ScheduleVariant.is_for_sundays_holydays,
                ReferenceSchedule.time,
            )
            .select_from(ReferenceSchedule)
            .join(ScheduleVariant, ReferenceSchedule.trip_id == ScheduleVariant.id)
            .where(ScheduleVariant.route_id.in_(route_ids))
        )
        rows = await self._session.execute(statement)
        result: list[ScheduleRow] = []
        for route_id, station_id, trip_id, labor, saturday, sunday, time in rows:
            minutes = time.hour * 60 + time.minute
            if labor:
                result.append(
                    ScheduleRow(
                        route_id=int(route_id),
                        station_id=int(station_id),
                        trip_id=int(trip_id),
                        day_type="weekdays",
                        minutes=minutes,
                    )
                )
            if saturday or sunday:
                result.append(
                    ScheduleRow(
                        route_id=int(route_id),
                        station_id=int(station_id),
                        trip_id=int(trip_id),
                        day_type="weekends",
                        minutes=minutes,
                    )
                )
        return result
