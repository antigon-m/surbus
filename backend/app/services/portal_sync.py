"""Наполнение локальной БД данными транспортного портала.

Портал отдаёт данные теми же командами Api10, которые обслуживает это
приложение, но локальная БД по умолчанию пуста: команды работают только с тем,
что уже импортировано. Модуль реализует идемпотентную синхронизацию: запись
обновляется по своему идентификатору, поэтому команду можно запускать повторно.

Синхронизируются справочники и геоданные (регионы, остановки, маршруты с
подмаршрутами, точками и остановками, связи остановка→маршрут), новости и
анимация движения транспорта. Эталонные расписания импортируются отдельной
фазой ``schedules`` (см. :mod:`app.services.schedule_sync`). Прогнозы не
импортируются: они меняются каждую минуту и в этой архитектуре отдаются по
запросу.
"""

import datetime as dt
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import batched
from typing import Any

from sqlalchemy import and_, delete, or_, select, true
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.news import News
from app.db.models.region import Region
from app.db.models.route import (
    Route,
    RoutePoint,
    RouteStation,
    RouteSubroute,
    StationRoute,
)
from app.db.models.station import Station
from app.db.models.tag import Tag
from app.db.models.vehicle_animation import VehicleAnimation
from app.db.models.vehicle_position import VehiclePosition
from app.services.portal import PortalClient

# Тип сущности для тэгов новостей (см. ``app.db.models.tag.Tag``).
NEWS_TAG_ENTITY_TYPE_ID = 63

_ROUTE_DEFAULTS: dict[str, Any] = {
    "name": "",
    "number": "",
    "route_type_id": 0,
    "short_name": "",
    "from_station": "",
    "to_station": "",
    "type": "",
    "route_regular_type_id": 0,
    "is_active": 1,
    "length": 0.0,
    "duration": 0.0,
    "note": None,
    "company_name": "",
    "price": 0.0,
    "tags": {},
}


@dataclass(slots=True)
class SyncStats:
    """Счётчики обработанных записей по фазам синхронизации."""

    regions: int = 0
    tags: int = 0
    stations: int = 0
    routes: int = 0
    subroutes: int = 0
    route_points: int = 0
    route_stations: int = 0
    station_routes: int = 0
    news: int = 0
    animations: int = 0
    animations_removed: int = 0
    schedules: int = 0
    schedule_points: int = 0
    forecast_stations: int = 0
    forecasts: int = 0
    vehicle_forecasts: int = 0
    forecast_failures: int = 0

    def lines(self) -> list[str]:
        """Человекочитаемый отчёт для CLI."""

        labels = {
            "regions": "регионов",
            "tags": "тэгов",
            "stations": "остановок",
            "routes": "маршрутов",
            "subroutes": "подмаршрутов",
            "route_points": "точек маршрутов",
            "route_stations": "остановок в маршрутах",
            "station_routes": "связей остановка→маршрут",
            "news": "новостей",
            "animations": "анимаций",
            "animations_removed": "анимаций удалено",
            "schedules": "рейсов в расписаниях",
            "schedule_points": "времён прохождения в расписаниях",
            "forecast_stations": "остановок с прогнозами",
            "forecasts": "прогнозов по остановкам",
            "vehicle_forecasts": "прогнозов по ТС",
            "forecast_failures": "неудачных запросов прогнозов",
        }
        return [
            f"{labels[field]}: {value}"
            for field, value in (
                ("regions", self.regions),
                ("tags", self.tags),
                ("stations", self.stations),
                ("routes", self.routes),
                ("subroutes", self.subroutes),
                ("route_points", self.route_points),
                ("route_stations", self.route_stations),
                ("station_routes", self.station_routes),
                ("news", self.news),
                ("animations", self.animations),
                ("animations_removed", self.animations_removed),
                ("schedules", self.schedules),
                ("schedule_points", self.schedule_points),
                ("forecast_stations", self.forecast_stations),
                ("forecasts", self.forecasts),
                ("vehicle_forecasts", self.vehicle_forecasts),
                ("forecast_failures", self.forecast_failures),
            )
            if value
        ]


def _as_str(value: Any) -> str:
    return "" if value is None else str(value)


def _as_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_bool(value: Any) -> bool:
    return bool(value)


def _as_utc(value: Any) -> dt.datetime | None:
    """Разобрать дату портала; время без зоны считается UTC."""

    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt.UTC)
    return parsed


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _mappings(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


async def sync_regions(session: AsyncSession, client: PortalClient) -> int:
    """Импортировать регионы (``getRegions.php``)."""

    items = _mappings(await client.call("getRegions.php", {}))
    processed = 0
    for item in items:
        region_id = _as_int(item.get("id"))
        if not region_id:
            continue
        region = await session.get(Region, region_id)
        values = {
            "name": _as_str(item.get("name")),
            "lat": _as_optional_float(item.get("lat")),
            "lng": _as_optional_float(item.get("lng")),
            "zoom": _as_optional_int(item.get("zoom")),
        }
        if region is None:
            session.add(Region(id=region_id, **values))
        else:
            for field, value in values.items():
                setattr(region, field, value)
        processed += 1
    await session.commit()
    return processed


async def sync_tags(
    session: AsyncSession,
    client: PortalClient,
    entity_type_ids: Sequence[int],
) -> int:
    """Импортировать тэги для указанных типов сущностей (``getTags.php``)."""

    processed = 0
    tags_by_id: dict[int, Tag] = {}
    for entity_type_id in entity_type_ids:
        items = _mappings(await client.call("getTags.php", {"forEntityTypeId": entity_type_id}))
        for item in items:
            tag_id = _as_int(item.get("id"))
            if not tag_id:
                continue
            tag = tags_by_id.get(tag_id)
            if tag is None:
                tag = await session.get(Tag, tag_id)
            tag_values: dict[str, Any] = {
                "name": _as_str(item.get("name")),
                "symbols": _as_optional_str(item.get("symbols")),
                "for_entity_type_id": entity_type_id,
            }
            if tag is None:
                tag = Tag(id=tag_id, **tag_values)
                session.add(tag)
            else:
                for field, value in tag_values.items():
                    setattr(tag, field, value)
            tags_by_id[tag_id] = tag
            processed += 1
    await session.commit()
    return processed


async def sync_stations(session: AsyncSession, client: PortalClient) -> int:
    """Импортировать остановки (``getStations.php``).

    Портал называет поля ``adress`` и ``shortname`` — сохраняем их в
    ``address`` и ``short_name``.
    """

    items = _mappings(await client.call("getStations.php", {}))
    processed = 0
    for item in items:
        station_id = _as_int(item.get("id"))
        if not station_id:
            continue
        station = await session.get(Station, station_id)
        values = {
            "name": _as_str(item.get("name")),
            "description": _as_optional_str(item.get("description")),
            "address": _as_optional_str(item.get("adress")),
            "direction": _as_optional_int(item.get("direction")),
            "lat": _as_float(item.get("lat")),
            "lng": _as_float(item.get("lng")),
            "short_name": _as_optional_str(item.get("shortname")),
            "tags": _mappings(item.get("tags")),
        }
        if station is None:
            session.add(Station(id=station_id, **values))
        else:
            for field, value in values.items():
                setattr(station, field, value)
        processed += 1
    await session.commit()
    return processed


def _route_values(item: dict[str, Any]) -> dict[str, Any]:
    """Собрать поля маршрута только из присутствующих в ответе ключей."""

    key_map: dict[str, tuple[str, Callable[[Any], Any]]] = {
        "name": ("name", _as_str),
        "number": ("number", _as_str),
        "routeTypeId": ("route_type_id", _as_int),
        "shortName": ("short_name", _as_str),
        "fromStation": ("from_station", _as_str),
        "toStation": ("to_station", _as_str),
        "type": ("type", _as_str),
        "companyName": ("company_name", _as_str),
        "price": ("price", _as_float),
        "routeRegularTypeId": ("route_regular_type_id", _as_int),
        "isActive": ("is_active", _as_int),
        "length": ("length", _as_float),
        "duration": ("duration", _as_float),
        "note": ("note", _as_optional_str),
    }
    values: dict[str, Any] = {}
    for source, (target, convert) in key_map.items():
        if source in item:
            values[target] = convert(item[source])
    if "tags" in item:
        tags = item["tags"]
        if isinstance(tags, list | dict):
            values["tags"] = tags
    return values


async def _upsert_route(
    session: AsyncSession,
    item: dict[str, Any],
    cache: dict[int, Route] | None = None,
) -> Route | None:
    route_id = _as_int(item.get("id"))
    if not route_id:
        return None

    values = _route_values(item)
    # ``autoflush`` отключён, поэтому ещё не добавленный в БД маршрут не найдётся
    # через ``session.get`` — его отдаёт локальный кэш вызывающей функции.
    route = cache.get(route_id) if cache is not None else None
    if route is None:
        route = await session.get(Route, route_id)
    if route is None:
        route = Route(id=route_id, **{**_ROUTE_DEFAULTS, **values})
        session.add(route)
    else:
        for field, value in values.items():
            setattr(route, field, value)
    if cache is not None:
        cache[route_id] = route
    return route


async def _delete_subroutes(session: AsyncSession, subroute_ids: Sequence[int]) -> None:
    if not subroute_ids:
        return
    await session.execute(delete(RoutePoint).where(RoutePoint.subroute_id.in_(subroute_ids)))
    await session.execute(delete(RouteStation).where(RouteStation.subroute_id.in_(subroute_ids)))
    await session.execute(delete(RouteSubroute).where(RouteSubroute.id.in_(subroute_ids)))


async def _replace_subroutes(
    session: AsyncSession,
    route_id: int,
    items: Sequence[dict[str, Any]],
) -> tuple[int, int, int]:
    """Заменить подмаршруты маршрута; вернуть число подмаршрутов, точек, остановок."""

    existing = list(
        await session.scalars(select(RouteSubroute.id).where(RouteSubroute.route_id == route_id))
    )
    await _delete_subroutes(session, existing)

    subroutes = points_total = stations_total = 0
    for item in items:
        subroute_id = _as_int(item.get("id"))
        if not subroute_id:
            continue

        # Подмаршрут мог перейти к другому маршруту — освобождаем идентификатор.
        foreign = await session.get(RouteSubroute, subroute_id)
        if foreign is not None and foreign.route_id != route_id:
            await _delete_subroutes(session, [subroute_id])

        subroute = RouteSubroute(
            id=subroute_id,
            route_id=route_id,
            name=_as_str(item.get("name")),
        )
        for point in _mappings(item.get("points")):
            subroute.points.append(
                RoutePoint(
                    lat=_as_float(point.get("lat")),
                    lng=_as_float(point.get("lng")),
                )
            )
        for station in _mappings(item.get("stations")):
            subroute.stations.append(
                RouteStation(
                    name=_as_str(station.get("name")),
                    description=_as_str(station.get("description")),
                    lat=_as_float(station.get("lat")),
                    lng=_as_float(station.get("lng")),
                    direction=_as_int(station.get("direction")),
                )
            )
        session.add(subroute)

        subroutes += 1
        points_total += len(subroute.points)
        stations_total += len(subroute.stations)

    return subroutes, points_total, stations_total


async def sync_routes(
    session: AsyncSession,
    client: PortalClient,
    *,
    route_ids: Sequence[int] | None = None,
) -> SyncStats:
    """Импортировать маршруты и их геометрию (``getRoutes.php``, ``getRouteById.php``)."""

    stats = SyncStats()
    items = _mappings(await client.call("getRoutes.php", {}))
    if route_ids is not None:
        wanted = set(route_ids)
        items = [item for item in items if _as_int(item.get("id")) in wanted]

    for item in items:
        if await _upsert_route(session, item) is not None:
            stats.routes += 1
    await session.commit()

    if route_ids is None:
        # Полная синхронизация: подмаршруты строятся заново по всем маршрутам.
        all_subroutes = list(await session.scalars(select(RouteSubroute.id)))
        await _delete_subroutes(session, all_subroutes)
        await session.commit()

    for item in items:
        route_id = _as_int(item.get("id"))
        detail = await client.call("getRouteById.php", {"id": route_id})
        if not isinstance(detail, dict):
            continue

        await _upsert_route(session, {**item, **detail})
        subroutes, points, stations = await _replace_subroutes(
            session,
            route_id,
            _mappings(detail.get("subroutes")),
        )
        stats.subroutes += subroutes
        stats.route_points += points
        stats.route_stations += stations
        await session.commit()

    return stats


async def sync_station_routes(
    session: AsyncSession,
    client: PortalClient,
    *,
    station_ids: Sequence[int] | None = None,
    limit: int | None = None,
) -> SyncStats:
    """Связать остановки с маршрутами (``getStationRoutes.php``).

    Портал не отдаёт эту связь списком, поэтому команда вызывается для каждой
    остановки. Дополнительно обновляются поля маршрута, которых нет в
    ``getRoutes.php``: активность, протяжённость, длительность и заметка.
    """

    stats = SyncStats()
    routes_by_id: dict[int, Route] = {}
    ids = (
        list(station_ids)
        if station_ids is not None
        else list(await session.scalars(select(Station.id).order_by(Station.id)))
    )
    if limit is not None:
        ids = ids[:limit]

    for index, station_id in enumerate(ids, start=1):
        items = _mappings(await client.call("getStationRoutes.php", {"sid": station_id}))
        await session.execute(delete(StationRoute).where(StationRoute.station_id == station_id))
        for item in items:
            route = await _upsert_route(session, item, routes_by_id)
            if route is None:
                continue
            session.add(StationRoute(station_id=station_id, route_id=route.id))
            stats.station_routes += 1
        if index % 50 == 0:
            await session.commit()

    await session.commit()
    return stats


async def sync_news(session: AsyncSession, client: PortalClient) -> int:
    """Импортировать новости и их тэги (``getNews.php``)."""

    items = _mappings(await client.call("getNews.php", {}))
    existing = {
        record.id: record
        for record in (await session.scalars(select(News).options(selectinload(News.tags)))).all()
    }

    processed = 0
    tags_by_id: dict[int, Tag] = {}
    for item in items:
        news_id = _as_int(item.get("id"))
        if not news_id:
            continue

        tags: list[Tag] = []
        for tag_item in _mappings(item.get("tags")):
            tag_id = _as_int(tag_item.get("id"))
            if not tag_id:
                continue
            tag = tags_by_id.get(tag_id)
            if tag is None:
                tag = await session.get(Tag, tag_id)
            tag_values: dict[str, Any] = {
                "name": _as_str(tag_item.get("name")),
                "symbols": _as_optional_str(tag_item.get("symbols")),
                "for_entity_type_id": NEWS_TAG_ENTITY_TYPE_ID,
            }
            if tag is None:
                tag = Tag(id=tag_id, **tag_values)
                session.add(tag)
            else:
                for field, value in tag_values.items():
                    setattr(tag, field, value)
            tags_by_id[tag_id] = tag
            tags.append(tag)

        values: dict[str, Any] = {
            "title": _as_str(item.get("title")),
            "content_html": _as_str(item.get("contentHtml")),
            "start_show_time_utc": _as_utc(item.get("startShowTimeUtc")),
        }
        record = existing.get(news_id)
        if record is None:
            record = News(id=news_id, **values)
            session.add(record)
        else:
            for field, value in values.items():
                setattr(record, field, value)
        record.tags = tags
        processed += 1

    await session.commit()
    return processed


def _animation_insert(session: AsyncSession) -> Any:
    """Выбрать ``INSERT ... ON CONFLICT`` для текущего диалекта.

    Как и для истории GPS, проект работает на SQLite (тесты, локальная
    разработка) и PostgreSQL; оба поддерживают upsert по указанным колонкам.
    """

    if session.get_bind().dialect.name == "postgresql":
        return postgresql_insert(VehicleAnimation)
    return sqlite_insert(VehicleAnimation)


def _animation_values(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "big_jump": _as_bool(item.get("bigJump")),
        "anim_points": _mappings(item.get("animPoints")),
        "gos_num": _as_optional_str(item.get("gosNum")),
        "garage_num": _as_optional_str(item.get("garageNum")),
        "nav_time": _as_optional_str(item.get("navTime")),
        "lat": _as_float(item.get("lat")),
        "lng": _as_float(item.get("lng")),
        "speed": _as_int(item.get("speed")),
        "dir": _as_int(item.get("dir")),
        "rid": _as_int(item.get("rid")),
        "srid": _as_int(item.get("srid")),
        "rtype": _as_optional_str(item.get("rtype")),
        "rnum": _as_optional_str(item.get("rnum")),
        "state_id": _as_int(item.get("stateId")),
        "low_floor": _as_bool(item.get("lowFloor")),
        "wifi": _as_bool(item.get("wifi")),
        "flags": _as_int(item.get("flags")),
        "device_code": _as_optional_str(item.get("deviceCode")),
    }


def _absent_animation_clause(
    devices: set[str],
    orphan_keys: set[int],
) -> Any:
    """Условие отбора анимаций, которых нет в свежей выдаче портала.

    Идентичность борта — ``device_code``: портал выдаёт новый ``key`` даже при
    неизменном ``navTime``, поэтому ``key`` не является идентичностью. Строки
    без кода устройства (``NULL``) сопоставляются только по ``key``: значение
    ``NULL`` не попадает в ``IN``, и такие записи иначе никогда бы не удалялись.
    """

    present: list[Any] = []
    if orphan_keys:
        present.append(VehicleAnimation.key.in_(orphan_keys))
    if devices:
        present.append(
            and_(
                VehicleAnimation.device_code.is_not(None),
                VehicleAnimation.device_code.in_(devices),
            )
        )
    if not present:
        return true()
    return ~or_(*present)


async def _replace_animations(
    session: AsyncSession,
    animations: dict[str, tuple[int, dict[str, Any]]],
    orphans: dict[int, dict[str, Any]],
    *,
    prune_absent: bool = False,
) -> int:
    """Свести таблицу текущих анимаций к последней выдаче портала.

    Таблица хранит **одну** строку на борт. Поскольку ``key`` меняется на
    каждом опросе, строки присутствующих устройств удаляются и вставляются
    заново под новым ключом; это и есть дедупликация.

    :param animations: строки с кодом устройства: ``device_code`` → (key, поля).
    :param orphans: строки без кода устройства: ``key`` → поля.
    :param prune_absent: удалить борта, которых больше нет в выдаче портала.
    :return: число удалённых «отсутствующих» строк (без учёта замен устройств).
    """

    devices = set(animations)
    orphan_keys = set(orphans)
    rows = [{"key": key, **values} for key, values in animations.values()]
    rows.extend({"key": key, **values} for key, values in orphans.items())

    if devices:
        await session.execute(
            delete(VehicleAnimation)
            .where(VehicleAnimation.device_code.in_(devices))
            .execution_options(synchronize_session=False)
        )

    removed = 0
    if prune_absent:
        result = await session.execute(
            delete(VehicleAnimation)
            .where(_absent_animation_clause(devices, orphan_keys))
            .execution_options(synchronize_session=False)
        )
        removed = _rowcount(result)

    if rows:
        statement = _animation_insert(session).values(rows)
        update_columns = {
            column: getattr(statement.excluded, column) for column in rows[0] if column != "key"
        }
        await session.execute(
            statement.on_conflict_do_update(index_elements=["key"], set_=update_columns)
        )

    await session.commit()
    return removed


async def sync_animation(
    session: AsyncSession,
    client: PortalClient,
    *,
    route_ids: Sequence[int] | None = None,
    batch_size: int = 100,
    prune: bool = True,
) -> SyncStats:
    """Импортировать текущее состояние транспорта (``getVehiclesAnimation.php``).

    Портал отдаёт анимацию только по списку маршрутов (``rids``), поэтому
    идентификаторы маршрутов берутся из аргумента или из ``getRoutes.php``.
    :param prune: удалить из БД транспорт, которого уже нет в выдаче портала.
    """

    stats = SyncStats()
    ids = (
        list(route_ids)
        if route_ids is not None
        else [_as_int(item.get("id")) for item in _mappings(await client.call("getRoutes.php", {}))]
    )
    ids = [route_id for route_id in ids if route_id]
    if not ids:
        return stats

    animations: dict[str, tuple[int, dict[str, Any]]] = {}
    orphans: dict[int, dict[str, Any]] = {}
    for chunk in batched(ids, batch_size):
        payload = _mapping(
            await client.call(
                "getVehiclesAnimation.php",
                {"curk": 0, "rids": ",".join(str(route_id) for route_id in chunk)},
            )
        )
        for item in _mappings(payload.get("anims")):
            key = _as_int(item.get("key"))
            if not key:
                continue
            values = _animation_values(item)
            device_code = values["device_code"]
            if device_code is None:
                orphans[key] = values
            else:
                animations[device_code] = (key, values)
            stats.animations += 1

    if animations or orphans:
        stats.animations_removed = await _replace_animations(
            session,
            animations,
            orphans,
            prune_absent=prune,
        )

    return stats


@dataclass(slots=True)
class CollectionStats:
    """Счётчики одного опроса транспорта при сборе статистики."""

    routes: int = 0
    animations: int = 0
    positions: int = 0
    animations_pruned: int = 0
    positions_pruned: int = 0

    def lines(self) -> list[str]:
        """Человекочитаемый отчёт для логов и CLI."""

        labels = (
            ("routes", "маршрутов"),
            ("animations", "анимаций"),
            ("positions", "новых GPS-меток"),
            ("animations_pruned", "удалено устаревших анимаций"),
            ("positions_pruned", "удалено устаревших GPS-меток"),
        )
        return [f"{label}: {value}" for field, label in labels if (value := getattr(self, field))]


def _position_values(key: int, item: dict[str, Any]) -> dict[str, Any] | None:
    """Собрать значения строки истории из одной записи анимации.

    Запись без кода устройства или времени GPS не пригодна для временного
    ряда — возвращается ``None``.
    """

    device_code = _as_optional_str(item.get("deviceCode"))
    nav_time = _as_utc(item.get("navTime"))
    if device_code is None or nav_time is None:
        return None
    return {
        "key": key,
        "device_code": device_code,
        "gos_num": _as_optional_str(item.get("gosNum")),
        "garage_num": _as_optional_str(item.get("garageNum")),
        "nav_time": nav_time,
        "lat": _as_float(item.get("lat")),
        "lng": _as_float(item.get("lng")),
        "speed": _as_int(item.get("speed")),
        "dir": _as_int(item.get("dir")),
        "rid": _as_int(item.get("rid")),
        "srid": _as_int(item.get("srid")),
        "rtype": _as_optional_str(item.get("rtype")),
        "rnum": _as_optional_str(item.get("rnum")),
        "state_id": _as_int(item.get("stateId")),
        "low_floor": _as_bool(item.get("lowFloor")),
        "wifi": _as_bool(item.get("wifi")),
        "flags": _as_int(item.get("flags")),
        "big_jump": _as_bool(item.get("bigJump")),
    }


def _position_insert(session: AsyncSession) -> Any:
    """Выбрать ``INSERT ... ON CONFLICT DO NOTHING`` для текущего диалекта.

    Проект поддерживает SQLite (тесты и локальная разработка) и PostgreSQL;
    оба диалекта поддерживают ``ON CONFLICT`` с указанием колонок.
    """

    if session.get_bind().dialect.name == "postgresql":
        return postgresql_insert(VehiclePosition)
    return sqlite_insert(VehiclePosition)


def _rowcount(result: Any) -> int:
    """Вернуть число затронутых строк, если драйвер его сообщает."""

    return max(int(getattr(result, "rowcount", 0) or 0), 0)


async def _store_positions(
    session: AsyncSession,
    rows: Sequence[dict[str, Any]],
) -> int:
    """Добавить GPS-метки, пропуская уже сохранённые.

    Уникальность пары ``device_code`` и ``nav_time`` обеспечивает БД, поэтому
    повторный опрос портала не создаёт дубликатов даже при гонке процессов.
    """

    unique: dict[tuple[str, dt.datetime], dict[str, Any]] = {}
    for row in rows:
        unique[(row["device_code"], row["nav_time"])] = row
    if not unique:
        return 0

    # ``RETURNING`` даёт точное число вставленных строк: при executemany
    # ``CursorResult.rowcount`` недоступен, а конфликтующие строки в выдачу
    # не попадают.
    statement = (
        _position_insert(session)
        .on_conflict_do_nothing(index_elements=["device_code", "nav_time"])
        .returning(VehiclePosition.id)
    )
    result = await session.execute(statement, list(unique.values()))
    inserted = len(result.scalars().all())
    await session.commit()
    return inserted


async def _collect_route_ids(
    session: AsyncSession,
    client: PortalClient,
    route_ids: Sequence[int] | None,
) -> list[int]:
    """Определить маршруты для опроса: аргумент, БД или справочник портала."""

    if route_ids is not None:
        return [route_id for route_id in route_ids if route_id]

    stored = list(await session.scalars(select(Route.id).order_by(Route.id)))
    if stored:
        return stored

    payload = _mappings(await client.call("getRoutes.php", {}))
    return [route_id for item in payload if (route_id := _as_int(item.get("id")))]


async def _prune_animations(session: AsyncSession, retention_minutes: int) -> int:
    """Удалить текущие анимации старше срока хранения.

    Записи с наибольшим ``key`` не удаляются, пока по ним приходит свежая
    анимация, поэтому ``maxkey`` остаётся монотонным.
    """

    cutoff = dt.datetime.now(dt.UTC) - dt.timedelta(minutes=retention_minutes)
    result = await session.execute(
        delete(VehicleAnimation)
        .where(VehicleAnimation.created_at < cutoff)
        # Массовое удаление не должно синхронизировать сессию: SQLite хранит
        # время без зоны, и построчная оценка условия падает на сравнении
        # naive/aware.
        .execution_options(synchronize_session=False)
    )
    await session.commit()
    return _rowcount(result)


async def _prune_positions(session: AsyncSession, retention_days: int) -> int:
    """Удалить историю GPS старше срока хранения (``0`` — хранить всё)."""

    if retention_days <= 0:
        return 0
    cutoff = dt.datetime.now(dt.UTC) - dt.timedelta(days=retention_days)
    result = await session.execute(
        delete(VehiclePosition)
        .where(VehiclePosition.nav_time < cutoff)
        .execution_options(synchronize_session=False)
    )
    await session.commit()
    return _rowcount(result)


async def collect_vehicle_positions(
    session: AsyncSession,
    client: PortalClient,
    *,
    route_ids: Sequence[int] | None = None,
    batch_size: int = 100,
    store_history: bool = True,
    animation_retention_minutes: int = 30,
    positions_retention_days: int = 0,
) -> CollectionStats:
    """Опросить портал и сохранить текущее состояние и историю GPS.

    Один вызов соответствует одному такту сбора: текущие анимации
    обновляются по ``key``, а новые GPS-метки добавляются в
    ``vehicle_positions``. Функция идемпотентна: повторный вызов с теми же
    данными не создаёт дубликатов и не меняет историю.

    :param route_ids: маршруты для опроса; по умолчанию — из таблицы ``routes``,
        а при её пустоте — из ``getRoutes.php``.
    :param batch_size: сколько маршрутов передавать в одном запросе ``rids``.
    :param store_history: сохранять ли GPS-метки в ``vehicle_positions``.
    :param animation_retention_minutes: срок хранения текущих анимаций; ``0``
        отключает очистку.
    :param positions_retention_days: глубина истории GPS; ``0`` — хранить всё.
    """

    stats = CollectionStats()
    ids = await _collect_route_ids(session, client, route_ids)
    if not ids:
        return stats
    stats.routes = len(ids)

    animations: dict[str, tuple[int, dict[str, Any]]] = {}
    orphans: dict[int, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    for chunk in batched(ids, batch_size):
        payload = _mapping(
            await client.call(
                "getVehiclesAnimation.php",
                {"curk": 0, "rids": ",".join(str(route_id) for route_id in chunk)},
            )
        )
        for item in _mappings(payload.get("anims")):
            key = _as_int(item.get("key"))
            if not key:
                continue
            values = _animation_values(item)
            device_code = values["device_code"]
            if device_code is None:
                orphans[key] = values
            else:
                animations[device_code] = (key, values)
            stats.animations += 1
            if store_history:
                position = _position_values(key, item)
                if position is not None:
                    rows.append(position)

    if animations or orphans:
        # Устаревшие борта дочищает _prune_animations по сроку хранения:
        # отсутствие маршрута в одном батче не должно сразу скрывать транспорт.
        await _replace_animations(session, animations, orphans)
    if store_history:
        stats.positions = await _store_positions(session, rows)
    if animation_retention_minutes > 0:
        stats.animations_pruned = await _prune_animations(session, animation_retention_minutes)
    stats.positions_pruned = await _prune_positions(session, positions_retention_days)

    return stats
