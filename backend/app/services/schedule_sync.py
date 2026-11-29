"""Импорт эталонных расписаний транспортного портала.

Портал отдаёт расписание остановки командой ``getStationSchedulesFull.php``:
для выбранной остановки, маршрута и даты возвращается список отправлений
(``points``) с временами и идентификаторами рейсов. Полноценного расписания по
всем остановкам портал не публикует — данные есть только на конечных
остановках подмаршрутов, поэтому импортируются именно они.

Каждое отправление превращается в вариант расписания (``ScheduleVariant``)
и записи прохождения остановок (``ReferenceSchedule``). Импорт идемпотентен:
варианты маршрута, сезона и набора флагов дней удаляются перед вставкой.

Импорт выполняет только ``python -m app.cli sync-portal --what schedules``:
конфигурация и БД не меняются автоматически.
"""

import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reference_schedule import (
    ReferenceSchedule,
    ScheduleVariant,
    Season,
)
from app.db.models.route import Route, RouteStation, RouteSubroute
from app.db.models.station import Station
from app.services.portal import PortalClient

# Код типа маршрута в запросе расписания выводится из ``routeTypeId`` портала.
_ROUTE_TYPE_CODES: dict[int, str] = {0: "Тр", 1: "А", 2: "Т", 3: "М", 4: "Тр"}

_WEEKDAY = "weekdays"
_WEEKEND = "weekends"
_PLAN_BASE_DATE = dt.date(2000, 1, 1)
_PORTAL_SEASON_NAME = "Портал"


@dataclass(slots=True)
class ScheduleStats:
    """Счётчики импорта расписаний."""

    routes: int = 0
    variants: int = 0
    points: int = 0

    def lines(self) -> list[str]:
        """Человекочитаемый отчёт для CLI."""

        labels = (
            ("routes", "маршрутов с расписанием"),
            ("variants", "рейсов (вариантов)"),
            ("points", "времён прохождения остановок"),
        )
        return [f"{label}: {value}" for field, label in labels if (value := getattr(self, field))]


@dataclass(slots=True)
class Departure:
    """Одно отправление расписания: время и времена прохождения остановок."""

    element_id: int
    start_time: dt.datetime
    entries: list[tuple[int, dt.datetime]] = field(default_factory=list)


def route_type_code(route: Route) -> str:
    """Код типа маршрута для запроса расписания."""

    value = (route.type or "").strip()
    if value:
        return value
    return _ROUTE_TYPE_CODES.get(route.route_type_id, "А")


def _parse_time(value: Any) -> dt.datetime | None:
    """Разобрать время портала ``HH:MM:SS`` в фиксированную дату."""

    if not isinstance(value, str):
        return None
    parts = value.split(":")
    try:
        hour, minute = int(parts[0]), int(parts[1])
        second = int(parts[2]) if len(parts) > 2 else 0
    except (IndexError, ValueError):
        return None
    if not (0 <= hour < 24 and 0 <= minute < 60 and 0 <= second < 60):
        return None
    return dt.datetime.combine(_PLAN_BASE_DATE, dt.time(hour, minute, second))


def parse_departures(payload: Any) -> list[Departure]:
    """Сгруппировать точки расписания по идентификатору рейса."""

    if not isinstance(payload, dict):
        return []
    points = payload.get("points")
    if not isinstance(points, list):
        return []

    groups: dict[int, list[tuple[int, dt.datetime]]] = {}
    for point in points:
        if not isinstance(point, dict):
            continue
        element_id = _as_int(point.get("scheduleElementId") or point.get("id"))
        station_id = _as_int(point.get("stationId"))
        moment = _parse_time(point.get("time"))
        if element_id is None or station_id is None or moment is None:
            continue
        groups.setdefault(element_id, []).append((station_id, moment))

    departures: list[Departure] = []
    for element_id, entries in groups.items():
        entries.sort(key=lambda item: item[1])
        departures.append(
            Departure(
                element_id=element_id,
                start_time=entries[0][1],
                entries=entries,
            )
        )
    departures.sort(key=lambda departure: (departure.start_time, departure.element_id))
    return departures


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _js_number(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return repr(value)


def _catalog_key(name: str, lat: float, lng: float) -> str:
    """Ключ сопоставления остановки — тот же, что в статистике."""

    normalized = " ".join(name.strip().lower().split())
    return f"{normalized}:{_js_number(lat)},{_js_number(lng)}"


def representative_dates(today: dt.date | None = None) -> list[tuple[dt.date, str]]:
    """Выбрать ближайшие будний и выходной дни для запроса расписания."""

    current = today or dt.date.today()
    tuesday = current + dt.timedelta(days=(1 - current.weekday()) % 7)
    saturday = current + dt.timedelta(days=(5 - current.weekday()) % 7)
    return [(tuesday, _WEEKDAY), (saturday, _WEEKEND)]


async def _season_for_date(session: AsyncSession, date: dt.date) -> Season:
    """Найти сезон, покрывающий дату, или создать служебный сезон портала."""

    season = await session.scalar(
        select(Season)
        .where(Season.start_date <= date, Season.end_date >= date)
        .order_by(Season.start_date.desc())
    )
    if season is not None:
        return season
    season = await session.scalar(select(Season).where(Season.name == _PORTAL_SEASON_NAME))
    if season is None:
        season = Season(
            name=_PORTAL_SEASON_NAME,
            start_date=dt.date(2000, 1, 1),
            end_date=dt.date(2100, 12, 31),
        )
        session.add(season)
        await session.flush()
    return season


async def _clear_variants(
    session: AsyncSession,
    route_id: int,
    season_id: int,
    *,
    labor: bool,
    saturday: bool,
    sunday: bool,
) -> None:
    """Удалить ранее импортированные варианты маршрута с теми же флагами."""

    variant_ids = list(
        await session.scalars(
            select(ScheduleVariant.id).where(
                ScheduleVariant.route_id == route_id,
                ScheduleVariant.season_id == season_id,
                ScheduleVariant.is_for_labor_days == labor,
                ScheduleVariant.is_for_saturdays == saturday,
                ScheduleVariant.is_for_sundays_holydays == sunday,
            )
        )
    )
    if not variant_ids:
        return
    await session.execute(
        delete(ReferenceSchedule).where(ReferenceSchedule.trip_id.in_(variant_ids))
    )
    await session.execute(delete(ScheduleVariant).where(ScheduleVariant.id.in_(variant_ids)))
    await session.flush()


async def _store_departures(
    session: AsyncSession,
    route_id: int,
    season_id: int,
    departures: list[Departure],
    station_ids: set[int],
    *,
    labor: bool,
    saturday: bool,
    sunday: bool,
) -> tuple[int, int]:
    """Сохранить отправления как варианты и записи расписания."""

    variants = points = 0
    for departure in departures:
        entries = [
            (station_id, moment)
            for station_id, moment in departure.entries
            if station_id in station_ids
        ]
        if not entries:
            continue
        variant = ScheduleVariant(
            route_id=route_id,
            season_id=season_id,
            start_time=departure.start_time.time(),
            is_for_labor_days=labor,
            is_for_saturdays=saturday,
            is_for_sundays_holydays=sunday,
        )
        session.add(variant)
        await session.flush()
        for station_id, moment in entries:
            session.add(
                ReferenceSchedule(
                    trip_id=variant.id,
                    station_id=station_id,
                    time=moment.time(),
                )
            )
            points += 1
        variants += 1
    await session.flush()
    return variants, points


async def _terminus_ids(
    session: AsyncSession,
    route_ids: list[int],
) -> dict[int, list[int]]:
    """Определить конечные остановки подмаршрутов маршрута в справочнике."""

    stations = list(
        await session.execute(select(Station.id, Station.name, Station.lat, Station.lng))
    )
    catalog = {_catalog_key(name, lat, lng): station_id for station_id, name, lat, lng in stations}
    station_ids = {station_id for station_id, *_ in stations}

    subroutes = list(
        await session.execute(
            select(RouteSubroute.id, RouteSubroute.route_id)
            .where(RouteSubroute.route_id.in_(route_ids))
            .order_by(RouteSubroute.route_id.asc(), RouteSubroute.id.asc())
        )
    )
    subroute_route = {subroute_id: route_id for subroute_id, route_id in subroutes}
    if not subroute_route:
        return {}

    route_stations = list(
        await session.execute(
            select(
                RouteStation.subroute_id,
                RouteStation.name,
                RouteStation.lat,
                RouteStation.lng,
            )
            .where(RouteStation.subroute_id.in_(subroute_route))
            .order_by(RouteStation.subroute_id.asc(), RouteStation.id.asc())
        )
    )
    last: dict[int, tuple[str, float, float]] = {}
    for subroute_id, name, lat, lng in route_stations:
        last[subroute_id] = (name, lat, lng)

    result: dict[int, list[int]] = {}
    for subroute_id, (name, lat, lng) in last.items():
        station_id = catalog.get(_catalog_key(name, lat, lng))
        if station_id is None or station_id not in station_ids:
            continue
        route_id = subroute_route[subroute_id]
        bucket = result.setdefault(route_id, [])
        if station_id not in bucket:
            bucket.append(station_id)
    return result


async def sync_schedules(
    session: AsyncSession,
    client: PortalClient,
    *,
    limit: int | None = None,
    today: dt.date | None = None,
) -> ScheduleStats:
    """Импортировать эталонные расписания конечных остановок маршрутов.

    :param limit: ограничить число маршрутов (для отладки).
    :param today: опорная дата для выбора буднего и выходного дня (тесты).
    """

    stats = ScheduleStats()
    routes = list(await session.scalars(select(Route).order_by(Route.id.asc())))
    if limit is not None:
        routes = routes[:limit]
    if not routes:
        return stats

    route_ids = [route.id for route in routes]
    termini = await _terminus_ids(session, route_ids)
    station_rows = await session.execute(select(Station.id))
    station_ids = {station_id for (station_id,) in station_rows}
    dates = representative_dates(today)

    for route in routes:
        sids = termini.get(route.id, [])
        if not sids:
            continue
        rtype = route_type_code(route)
        imported = False
        for date, day_type_name in dates:
            season = await _season_for_date(session, date)
            labor = day_type_name == _WEEKDAY
            saturday = day_type_name == _WEEKEND
            sunday = day_type_name == _WEEKEND
            await _clear_variants(
                session,
                route.id,
                season.id,
                labor=labor,
                saturday=saturday,
                sunday=sunday,
            )
            for sid in sids:
                payload = await client.call(
                    "getStationSchedulesFull.php",
                    {
                        "wuid": -1,
                        "sid": sid,
                        "rtype": rtype,
                        "rnum": route.number,
                        "date": date.isoformat(),
                    },
                    extra={"w": -1},
                )
                departures = parse_departures(payload)
                if not departures:
                    continue
                variants, points = await _store_departures(
                    session,
                    route.id,
                    season.id,
                    departures,
                    station_ids,
                    labor=labor,
                    saturday=saturday,
                    sunday=sunday,
                )
                stats.variants += variants
                stats.points += points
                imported = True
        if imported:
            stats.routes += 1
        await session.commit()

    return stats
