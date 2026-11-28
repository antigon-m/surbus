"""Импорт эталонных расписаний транспортного портала.

Портал отдаёт расписание остановки командой ``getStationSchedulesFull.php``:
для выбранной остановки, маршрута и даты возвращается список отправлений
(``points``) с временами и идентификаторами рейсов. Полноценного расписания по
всем остановкам портал не публикует — данные есть только на конечных
остановках подмаршрутов, поэтому импортируются именно они.

Каждое отправление превращается в рейс (``Trip``) с вариантом
(``TripVariant``) и записями прохождения остановок (``ReferenceSchedule``).
Импорт идемпотентен: варианты маршрута и типа дня удаляются перед вставкой.

Импорт выполняет только ``python -m app.cli sync-portal --what schedules``:
конфигурация и БД не меняются автоматически.
"""

import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reference_schedule import (
    DayType,
    ReferenceSchedule,
    Trip,
    TripVariant,
)
from app.db.models.route import Route, RouteStation, RouteSubroute
from app.db.models.station import Station
from app.services.portal import PortalClient

# Код типа маршрута в запросе расписания выводится из ``routeTypeId`` портала.
_ROUTE_TYPE_CODES: dict[int, str] = {0: "Тр", 1: "А", 2: "Т", 3: "М", 4: "Тр"}

_WEEKDAY = "weekdays"
_WEEKEND = "weekends"
_PLAN_BASE_DATE = dt.date(2000, 1, 1)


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


async def _day_type(session: AsyncSession, name: str) -> DayType:
    """Найти или создать тип дня расписания."""

    day_type = await session.scalar(select(DayType).where(DayType.name == name))
    if day_type is None:
        day_type = DayType(name=name)
        session.add(day_type)
        await session.flush()
    return day_type


async def _clear_variants(
    session: AsyncSession,
    route_id: int,
    day_type_id: int,
) -> None:
    """Удалить ранее импортированные варианты маршрута и типа дня."""

    variant_ids = list(
        await session.scalars(
            select(TripVariant.id).where(
                TripVariant.route_id == route_id,
                TripVariant.day_type_id == day_type_id,
            )
        )
    )
    if not variant_ids:
        return
    await session.execute(
        delete(ReferenceSchedule).where(ReferenceSchedule.trip_id.in_(variant_ids))
    )
    await session.execute(delete(TripVariant).where(TripVariant.id.in_(variant_ids)))
    await session.flush()
    # Удаляем рейсы, у которых не осталось вариантов.
    await session.execute(delete(Trip).where(~Trip.id.in_(select(TripVariant.trip_id))))
    await session.flush()


async def _store_departures(
    session: AsyncSession,
    route_id: int,
    day_type: DayType,
    departures: list[Departure],
    station_ids: set[int],
) -> tuple[int, int]:
    """Сохранить отправления как рейсы, варианты и записи расписания."""

    variants = points = 0
    for departure in departures:
        entries = [
            (station_id, moment)
            for station_id, moment in departure.entries
            if station_id in station_ids
        ]
        if not entries:
            continue
        trip = Trip()
        session.add(trip)
        await session.flush()
        variant = TripVariant(
            route_id=route_id,
            trip_id=trip.id,
            day_type_id=day_type.id,
            start_time=departure.start_time,
        )
        session.add(variant)
        await session.flush()
        for station_id, moment in entries:
            session.add(
                ReferenceSchedule(
                    trip_id=variant.id,
                    station_id=station_id,
                    time=moment,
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
        for sid in sids:
            for date, day_type_name in dates:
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
                day_type = await _day_type(session, day_type_name)
                await _clear_variants(session, route.id, day_type.id)
                variants, points = await _store_departures(
                    session,
                    route.id,
                    day_type,
                    departures,
                    station_ids,
                )
                stats.variants += variants
                stats.points += points
                imported = True
        if imported:
            stats.routes += 1
        await session.commit()

    return stats
