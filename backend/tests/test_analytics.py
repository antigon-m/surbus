"""Тесты REST-статистики движения по истории GPS-наблюдений.

Сценарии используют SQLite в памяти: в БД добавляются справочные остановки,
маршрут с подмаршрутом и остановками, а также GPS-метки устройства. Сеть не
используется — сервис читает только локальную историю.
"""

import datetime as dt
import io
from collections.abc import AsyncIterator

import pytest
from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reference_schedule import ReferenceSchedule, ScheduleVariant, Season
from app.db.models.route import Route, RoutePoint, RouteStation, RouteSubroute
from app.db.models.station import Station
from app.db.models.station_forecast import StationForecast
from app.db.models.vehicle_position import VehiclePosition
from app.services.analytics_cache import TTLCache

pytestmark = pytest.mark.anyio

OVERVIEW_ENDPOINT = "/api/v1/analytics/overview"
TRIPS_ENDPOINT = "/api/v1/analytics/trips"
EXPORT_CSV_ENDPOINT = "/api/v1/analytics/export.csv"
EXPORT_XLSX_ENDPOINT = "/api/v1/analytics/export.xlsx"
REALTIME_ENDPOINT = "/api/v1/analytics/realtime"

STATION_ONE = (61.0, 73.0)
STATION_TWO = (61.1, 73.1)


def _route(
    route_id: int = 1,
    *,
    number: str = "1",
    company: str = "Сургуттранс",
) -> Route:
    """Собрать маршрут с минимальным набором обязательных полей."""

    return Route(
        id=route_id,
        name=f"Маршрут {number}",
        number=number,
        route_type_id=1,
        short_name=number,
        from_station="Начальная",
        to_station="Конечная",
        type="bus",
        route_regular_type_id=1,
        is_active=1,
        length=10.0,
        duration=30.0,
        note=None,
        company_name=company,
        price=30.0,
        tags={},
    )


def _position(
    key: int,
    when: dt.datetime,
    *,
    device: str = "dev-1",
    rid: int = 1,
    srid: int = 100,
    lat: float = STATION_ONE[0],
    lng: float = STATION_ONE[1],
) -> VehiclePosition:
    """Собрать одну GPS-метку устройства."""

    return VehiclePosition(
        key=key,
        device_code=device,
        nav_time=when,
        lat=lat,
        lng=lng,
        rid=rid,
        srid=srid,
        rnum=str(rid),
    )


@pytest.fixture
async def reference(session: AsyncSession) -> AsyncIterator[None]:
    """Заполнить справочники: две остановки, маршрут и подмаршрут."""

    session.add_all(
        [
            Station(id=1, name="Улица Ленина", lat=STATION_ONE[0], lng=STATION_ONE[1]),
            Station(id=2, name="Площадь", lat=STATION_TWO[0], lng=STATION_TWO[1]),
            _route(),
            RouteSubroute(id=100, route_id=1, name="Прямой"),
            RouteStation(
                subroute_id=100,
                name="Улица Ленина",
                description="",
                lat=STATION_ONE[0],
                lng=STATION_ONE[1],
                direction=0,
            ),
            RouteStation(
                subroute_id=100,
                name="Площадь",
                description="",
                lat=STATION_TWO[0],
                lng=STATION_TWO[1],
                direction=0,
            ),
        ]
    )
    await session.commit()
    yield


def _plan(hour: int, minute: int) -> dt.time:
    """Плановое время расписания на фиксированной дате."""

    return dt.time(hour, minute)


def _far_position(
    key: int,
    when: dt.datetime,
    *,
    device: str = "dev-x",
    rid: int = 1,
    srid: int = 100,
    lat: float = 62.0,
    lng: float = 73.0,
    speed: int = 0,
    big_jump: bool = False,
) -> VehiclePosition:
    """GPS-метка вне линии маршрута для проверки счётчиков дефектов."""

    return VehiclePosition(
        key=key,
        device_code=device,
        nav_time=when,
        lat=lat,
        lng=lng,
        rid=rid,
        srid=srid,
        rnum=str(rid),
        speed=speed,
        big_jump=big_jump,
    )


def _visits_to_station_one() -> list[VehiclePosition]:
    """Четыре прибытия на остановку с интервалами 10, 15 и 35 минут.

    Время в UTC: местное Сургута (UTC+5) — 10:00, 10:10, 10:25 и 11:00
    2 ноября 2026 года (понедельник). Медиана интервалов — 15 минут.
    """

    base = dt.datetime(2026, 11, 2, 5, 0)
    offsets = (0, 10, 25, 60)
    return [
        _position(index + 1, base + dt.timedelta(minutes=offset))
        for index, offset in enumerate(offsets)
    ]


async def test_overview_aggregates_real_visits(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    session.add_all(_visits_to_station_one())
    await session.commit()

    response = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})

    assert response.status_code == 200
    body = response.json()

    assert body["source"] == "vehicle_positions"
    assert body["meta"]["positions"] == 4
    assert body["meta"]["visits"] == 4
    assert body["meta"]["samples"] == 3
    assert body["meta"]["utcOffsetHours"] == 5

    summary = body["summary"]
    assert summary["count"] == 3
    assert summary["rate"] == 33
    assert summary["score"] == 16
    # Среднее и медиана считаются по всем прибытиям, включая ранние.
    assert summary["average"] == 5.0
    assert summary["median"] == 0.0
    assert summary["lateAverage"] == 20.0
    assert summary["lateMedian"] == 20.0
    assert summary["early"] == 1
    assert summary["earlyRate"] == 33.3
    assert summary["p90"] == 20
    # Расписаний нет — выпавшие рейсы и потери GPS не определяются.
    assert summary["missed"] is None
    assert summary["missing"] is None
    assert summary["cancelled"] is None

    assert body["intervals"]["samples"] == 3
    assert body["intervals"]["rate"] == 67
    assert body["intervals"]["paired"] == 0
    assert body["meta"]["planSources"] == ["median"]

    # Идентификатор остановки совпадает со справочником ``stations``.
    assert body["ranking"]["route"]["1"]["count"] == 3
    assert body["ranking"]["stop"]["1"]["count"] == 3
    # Ячейка «маршрут 1, день 2»: ключ 1 * 32 + 2.
    assert body["cells"]["route"]["34"]["count"] == 3
    assert body["hours"]["10"]["count"] == 3

    carrier = body["carriers"]["entries"][0]
    assert carrier["name"] == "Сургуттранс"
    assert carrier["routes"] == 1
    assert carrier["lateShare"] == 33.3
    assert carrier["averageDelay"] == 5.0
    assert body["carriers"]["unassigned"] == 0

    assert [point["month"] for point in body["points"]] == ["2026-11"]
    assert body["points"][0]["rate"] == 33


async def test_overview_returns_empty_report_without_positions(
    client: AsyncClient,
    reference: None,
) -> None:
    response = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})

    assert response.status_code == 200
    body = response.json()

    assert body["meta"]["positions"] == 0
    assert body["meta"]["samples"] == 0
    assert body["summary"]["count"] == 0
    assert body["summary"]["rate"] is None
    assert body["ranking"] == {"route": {}, "stop": {}}
    assert body["hours"] == {}
    assert [point["month"] for point in body["points"]] == ["2026-11"]
    assert body["points"][0]["rate"] is None


async def test_overview_filters_day_type_and_part(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    session.add_all(_visits_to_station_one())
    await session.commit()

    weekday = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "dayType": "weekdays"},
    )
    weekend = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "dayType": "weekends"},
    )
    morning = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "partId": "morning"},
    )
    afternoon = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "partId": "afternoon"},
    )

    assert weekday.json()["meta"]["samples"] == 3
    assert weekend.json()["meta"]["samples"] == 0
    assert morning.json()["meta"]["samples"] == 3
    assert afternoon.json()["meta"]["samples"] == 0


async def test_overview_filters_by_route_and_stop(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    session.add_all(_visits_to_station_one())
    await session.commit()

    by_route = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "routeId": 1},
    )
    by_other_route = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "routeId": 2},
    )
    by_stop = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "stopId": 1},
    )
    by_other_stop = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "stopId": 2},
    )

    assert by_route.json()["meta"]["samples"] == 3
    assert by_other_route.json()["meta"]["samples"] == 0
    assert by_stop.json()["meta"]["samples"] == 3
    assert by_other_stop.json()["meta"]["samples"] == 0


async def test_overview_maps_uncatalogued_stop_to_negative_id(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    # Подмаршрут без остановки в справочнике: идентификатор вычисляется хешем.
    session.add_all(
        [
            _route(2, number="2", company=""),
            RouteSubroute(id=200, route_id=2, name="Обратный"),
            RouteStation(
                subroute_id=200,
                name="Новая остановка",
                description="",
                lat=61.5,
                lng=73.5,
                direction=0,
            ),
        ]
    )
    await session.commit()

    base = dt.datetime(2026, 11, 2, 5, 0)
    session.add_all(
        [
            _position(
                index + 10,
                base + dt.timedelta(minutes=offset),
                device="dev-9",
                rid=2,
                srid=200,
                lat=61.5,
                lng=73.5,
            )
            for index, offset in enumerate((0, 10, 25))
        ]
    )
    await session.commit()

    response = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})
    body = response.json()

    stop_ids = [int(key) for key in body["ranking"]["stop"]]
    assert any(stop_id < 0 for stop_id in stop_ids)
    # У маршрута без перевозчика прибытия попадают в «неразмеченные».
    assert body["carriers"]["unassigned"] == 1


async def test_trips_returns_day_details(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    session.add_all(_visits_to_station_one())
    await session.commit()

    response = await client.get(
        TRIPS_ENDPOINT,
        params={"month": "2026-11", "day": 2, "group": "route", "id": 1},
    )

    assert response.status_code == 200
    body = response.json()

    assert body["month"] == "2026-11"
    assert body["group"] == "route"
    assert len(body["trips"]) == 3
    assert [trip["plan"] for trip in body["trips"]] == [615, 625, 640]
    assert [trip["deviation"] for trip in body["trips"]] == [-5, 0, 20]
    assert [trip["status"] for trip in body["trips"]] == ["early", "onTime", "late"]
    assert body["trips"][0]["id"] == "2026-11-2-1-1-0"
    assert body["trips"][0]["runId"] == "2026-11-2-1-1"


async def test_trips_filters_by_group_and_day(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    session.add_all(_visits_to_station_one())
    await session.commit()

    by_stop = await client.get(
        TRIPS_ENDPOINT,
        params={"month": "2026-11", "day": 2, "group": "stop", "id": 1},
    )
    wrong_day = await client.get(
        TRIPS_ENDPOINT,
        params={"month": "2026-11", "day": 3, "group": "route", "id": 1},
    )
    wrong_id = await client.get(
        TRIPS_ENDPOINT,
        params={"month": "2026-11", "day": 2, "group": "route", "id": 2},
    )

    assert len(by_stop.json()["trips"]) == 3
    assert wrong_day.json()["trips"] == []
    assert wrong_id.json()["trips"] == []


async def test_endpoints_reject_invalid_query(client: AsyncClient) -> None:
    bad_month = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-13"})
    missing_id = await client.get(
        TRIPS_ENDPOINT,
        params={"month": "2026-11", "day": 2, "group": "route"},
    )

    assert bad_month.status_code == 422
    assert missing_id.status_code == 422


async def test_openapi_documents_analytics(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    overview = paths[OVERVIEW_ENDPOINT]["get"]
    assert overview["tags"] == ["REST API: Analytics"]
    assert overview["summary"] == "Получить статистику движения за месяц (REST)"
    assert paths[TRIPS_ENDPOINT]["get"]["tags"] == ["REST API: Analytics"]


async def test_overview_reuses_cached_response(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    session.add_all(_visits_to_station_one())
    await session.commit()

    first = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})
    # Добавляем новую метку: без кэша второй ответ увидел бы 5 меток, а с
    # кэшем в пределах TTL отдаётся ранее посчитанный результат.
    session.add(_position(5, dt.datetime(2026, 11, 2, 6, 30)))
    await session.commit()
    second = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})

    assert first.json()["meta"]["positions"] == 4
    assert second.json()["meta"]["positions"] == 4


async def test_overview_reports_gps_defects(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Счётчики дефектов: скачок, залипание, вне линии и потеря GPS."""

    base = dt.datetime(2026, 11, 2, 3, 0)
    rows = [_far_position(index + 1, base + dt.timedelta(minutes=index)) for index in range(5)]
    # Разрыв во времени 06 мин (> 180 с) и движущаяся метка вне линии.
    rows.append(_far_position(6, base + dt.timedelta(minutes=10), lat=62.0, lng=73.001, speed=20))
    # Резкий скачок координат исключается из расчёта.
    rows.append(
        _far_position(
            7,
            base + dt.timedelta(minutes=11),
            lat=62.0,
            lng=73.001,
            speed=20,
            big_jump=True,
        )
    )
    session.add_all(rows)
    await session.commit()

    response = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})

    assert response.status_code == 200
    defects = response.json()["meta"]["defects"]
    assert defects["bigJump"] == 1
    assert defects["stuck"] == 1
    assert defects["offRoute"] == 1
    assert defects["gpsLoss"] == 1


async def test_overview_off_route_uses_route_polyline(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Движение вдоль полилинии не считается «вне линии» даже вдали от остановок."""

    base = dt.datetime(2026, 11, 2, 3, 0)
    # Полилиния идёт вдоль lng=73.5, а остановки подмаршрута — в другом районе.
    session.add_all(
        RoutePoint(subroute_id=100, lat=61.5 + index * 0.002, lng=73.5) for index in range(11)
    )
    session.add_all(
        [
            _far_position(1, base, lat=61.5, lng=73.5, speed=30),
            _far_position(2, base + dt.timedelta(minutes=1), lat=61.502, lng=73.5, speed=30),
            # Ушёл за конец линии — эта метка действительно вне коридора.
            _far_position(3, base + dt.timedelta(minutes=2), lat=61.6, lng=73.5, speed=30),
        ]
    )
    await session.commit()

    response = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})

    assert response.status_code == 200
    assert response.json()["meta"]["defects"]["offRoute"] == 1


async def test_overview_uses_reference_schedule(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Плановая норма берётся из расписания, а пропуски считаются от него."""

    season = Season(
        name="Портал",
        start_date=dt.date(2000, 1, 1),
        end_date=dt.date(2100, 12, 31),
    )
    session.add(season)
    await session.flush()

    weekday_variant = ScheduleVariant(
        route_id=1,
        start_time=_plan(10, 15),
        season_id=season.id,
        is_for_labor_days=True,
    )
    weekend_variant = ScheduleVariant(
        route_id=1,
        start_time=_plan(11, 0),
        season_id=season.id,
        is_for_saturdays=True,
        is_for_sundays_holydays=True,
    )
    session.add_all([weekday_variant, weekend_variant])
    await session.flush()

    session.add_all(
        [
            ReferenceSchedule(trip_id=weekday_variant.id, station_id=1, time=_plan(10, 15)),
            ReferenceSchedule(trip_id=weekend_variant.id, station_id=1, time=_plan(11, 0)),
        ]
    )
    # Одно прибытие в будний день 2 ноября: локально 10:10 (UTC 05:10).
    session.add(_position(1, dt.datetime(2026, 11, 2, 5, 10)))
    await session.commit()

    response = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "dayType": "weekdays"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["planSources"] == ["schedule"]

    summary = body["summary"]
    assert summary["count"] == 1
    assert summary["early"] == 1
    # План на 10:15 даёт отклонение -5 мин; в ноябре 21 будний день.
    assert summary["missed"] == 20
    assert summary["missing"] == 20
    assert summary["cancelled"] == 0

    trips = await client.get(
        TRIPS_ENDPOINT,
        params={"month": "2026-11", "day": 2, "group": "route", "id": 1},
    )
    trip = trips.json()["trips"][0]
    assert trip["plan"] == 615
    assert trip["deviation"] == -5
    assert trip["status"] == "early"


async def test_overview_counts_missed_run_once_across_stations(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Пропуск рейса на нескольких остановках — один выпавший рейс.

    Без дедупликации отсутствие прибытия на каждой остановке считалось бы
    отдельным выпавшим рейсом и завышало показатель в число раз, равное
    количеству остановок маршрута.
    """

    season = Season(
        name="Портал",
        start_date=dt.date(2000, 1, 1),
        end_date=dt.date(2100, 12, 31),
    )
    session.add(season)
    await session.flush()

    weekday_variant = ScheduleVariant(
        route_id=1,
        start_time=_plan(10, 15),
        season_id=season.id,
        is_for_labor_days=True,
    )
    weekend_variant = ScheduleVariant(
        route_id=1,
        start_time=_plan(11, 0),
        season_id=season.id,
        is_for_saturdays=True,
        is_for_sundays_holydays=True,
    )
    session.add_all([weekday_variant, weekend_variant])
    await session.flush()

    session.add_all(
        [
            ReferenceSchedule(trip_id=weekday_variant.id, station_id=1, time=_plan(10, 15)),
            ReferenceSchedule(trip_id=weekday_variant.id, station_id=2, time=_plan(10, 25)),
            ReferenceSchedule(trip_id=weekend_variant.id, station_id=1, time=_plan(11, 0)),
            ReferenceSchedule(trip_id=weekend_variant.id, station_id=2, time=_plan(11, 10)),
            # Метка вне остановок загружает расписание маршрута, но не даёт прибытий.
            _far_position(1, dt.datetime(2026, 11, 2, 3, 0)),
        ]
    )
    await session.commit()

    response = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "dayType": "weekdays"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["samples"] == 0
    summary = body["summary"]
    # В ноябре 21 будний день и один будничный вариант: 21 рейс, а не 42.
    assert summary["missed"] == 21
    assert summary["missing"] == 21
    assert summary["cancelled"] == 0


async def test_carriers_ranked_by_late_share(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    """Перевозчики сортируются по доле опозданий, с контактами."""

    session.add_all(
        [
            Station(id=1, name="Улица Ленина", lat=STATION_ONE[0], lng=STATION_ONE[1]),
            Station(id=2, name="Площадь", lat=STATION_TWO[0], lng=STATION_TWO[1]),
            _route(1, number="61", company=""),
            _route(2, number="29", company=""),
            RouteSubroute(id=100, route_id=1, name="Прямой"),
            RouteSubroute(id=200, route_id=2, name="Прямой"),
        ]
    )
    for subroute_id in (100, 200):
        session.add_all(
            [
                RouteStation(
                    subroute_id=subroute_id,
                    name="Улица Ленина",
                    description="",
                    lat=STATION_ONE[0],
                    lng=STATION_ONE[1],
                    direction=0,
                ),
                RouteStation(
                    subroute_id=subroute_id,
                    name="Площадь",
                    description="",
                    lat=STATION_TWO[0],
                    lng=STATION_TWO[1],
                    direction=0,
                ),
            ]
        )
    await session.commit()

    base = dt.datetime(2026, 11, 2, 5, 0)
    # СПОПАТ (маршрут 61): интервалы 10, 15, 35 → опоздание 1 из 3.
    session.add_all(
        [
            _position(index + 1, base + dt.timedelta(minutes=offset), device="bus-a", srid=100)
            for index, offset in enumerate((0, 10, 25, 60))
        ]
    )
    # СПАТО (маршрут 29): равные интервалы 10, 10 → без опозданий.
    session.add_all(
        [
            _position(
                10 + index,
                base + dt.timedelta(minutes=offset),
                device="bus-b",
                rid=2,
                srid=200,
            )
            for index, offset in enumerate((0, 10, 20))
        ]
    )
    await session.commit()

    response = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})

    assert response.status_code == 200
    entries = response.json()["carriers"]["entries"]
    assert [entry["short"] for entry in entries] == ["АО «СПОПАТ»", "ОАО «СПАТО»"]

    first = entries[0]
    assert first["routeNumbers"] == ["61"]
    assert first["lateShare"] == 33.3
    assert first["averageDelay"] == 5.0
    assert first["director"] == "Цветков Сергей Сергеевич"
    assert first["email"] == "info@spopat.ru"

    assert entries[1]["lateShare"] == 0.0


def test_ttl_cache_expires_and_evicts() -> None:
    cache: TTLCache[str, int] = TTLCache(2)

    cache.put("a", 1, ttl_s=0)
    assert cache.get("a") is None

    cache.put("a", 1, ttl_s=60)
    cache.put("b", 2, ttl_s=60)
    assert cache.get("a") == 1

    # Третий элемент вытесняет самый старый из-за ограничения размера.
    cache.put("c", 3, ttl_s=60)
    assert cache.get("b") == 2
    assert cache.get("c") == 3
    assert cache.get("a") is None


async def test_counts_expose_average_deviation(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Агрегаты содержат среднее отклонение — оно нужно для сортировки по |откл.|."""

    session.add_all(_visits_to_station_one())
    await session.commit()

    body = (await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})).json()

    # Отклонения −5, 0 и +20 мин дают среднее 5.0.
    assert body["ranking"]["route"]["1"]["average"] == 5.0
    assert body["ranking"]["stop"]["1"]["average"] == 5.0
    assert body["cells"]["route"]["34"]["average"] == 5.0


async def test_overview_filters_by_subroute(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Фильтр направления считает прибытия только выбранного подмаршрута."""

    session.add(RouteSubroute(id=101, route_id=1, name="Обратный"))
    for name, lat, lng in (
        ("Улица Ленина", *STATION_ONE),
        ("Площадь", *STATION_TWO),
    ):
        session.add(
            RouteStation(
                subroute_id=101,
                name=name,
                description="",
                lat=lat,
                lng=lng,
                direction=0,
            )
        )
    await session.commit()

    base = dt.datetime(2026, 11, 2, 5, 0)
    session.add_all(
        [
            _position(index + 1, base + dt.timedelta(minutes=offset), device="dev-a")
            for index, offset in enumerate((0, 10, 25, 60))
        ]
    )
    session.add_all(
        [
            _position(index + 10, base + dt.timedelta(minutes=offset), device="dev-b", srid=101)
            for index, offset in enumerate((5, 35))
        ]
    )
    await session.commit()

    combined = await client.get(OVERVIEW_ENDPOINT, params={"month": "2026-11"})
    forward = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "subrouteId": 100},
    )
    backward = await client.get(
        OVERVIEW_ENDPOINT,
        params={"month": "2026-11", "subrouteId": 101},
    )

    # 3 интервала прямого направления и 1 обратного.
    assert combined.json()["meta"]["samples"] == 4
    assert forward.json()["meta"]["samples"] == 3
    assert backward.json()["meta"]["samples"] == 1
    assert forward.json()["period"]["subrouteId"] == 100
    # Расписание не различает направления — выпавшие рейсы не считаются.
    assert forward.json()["summary"]["missed"] is None


async def test_export_csv_mirrors_report(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """CSV повторяет отчёт и отдаётся как файл с подписями."""

    session.add_all(_visits_to_station_one())
    await session.commit()

    response = await client.get(EXPORT_CSV_ENDPOINT, params={"month": "2026-11"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]

    text = response.content.decode("utf-8-sig")
    assert "Сводка" in text
    assert "Среднее отклонение, мин" in text
    assert "№1 · Маршрут 1" in text
    assert "Улица Ленина" in text


async def test_export_xlsx_has_sheets(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """XLSX — книга с отдельным листом на каждую таблицу отчёта."""

    session.add_all(_visits_to_station_one())
    await session.commit()

    response = await client.get(EXPORT_XLSX_ENDPOINT, params={"month": "2026-11"})

    assert response.status_code == 200
    assert response.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    workbook = load_workbook(io.BytesIO(response.content))
    expected = {"Параметры", "Сводка", "Маршруты", "Остановки", "Перевозчики", "Часы", "Дефекты"}
    assert expected <= set(workbook.sheetnames)
    assert workbook["Сводка"]["A1"].value == "Показатель"


def _forecast(
    station_id: int,
    *,
    updated_at: dt.datetime,
    arrival: int = 300,
    route_id: int = 1,
    subroute_id: int = 100,
) -> StationForecast:
    """Собрать строку прогноза прибытия с заданным временем получения."""

    return StationForecast(
        station_id=station_id,
        device_code="dev-f",
        route_id=route_id,
        route_short_name="1",
        route_name="Маршрут 1",
        route_number="1",
        route_type_id=1,
        subroute_id=subroute_id,
        last_station="Начальная",
        where_go="Конечная",
        arrival_time_in_sec=arrival,
        type_id=1,
        vehicle_tag_ids=[],
        updated_at=updated_at,
    )


async def test_realtime_without_schedule_has_no_deviation(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Без расписания прогноз отдаётся без плана и отклонения."""

    session.add(_forecast(1, updated_at=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=5)))
    await session.commit()

    response = await client.get(REALTIME_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "station_forecasts"
    assert body["available"] is True
    assert body["forecasts"] == 1
    assert body["stale"] == 0
    item = body["items"][0]
    assert item["plan"] is None
    assert item["deviation"] is None
    assert item["status"] is None
    assert item["arrivalInSec"] == 300


async def test_realtime_matches_forecast_with_schedule(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Прогноз сопоставляется с ближайшим плановым временем расписания."""

    now = dt.datetime.now(dt.UTC).replace(second=0, microsecond=0)
    updated = now - dt.timedelta(minutes=10)
    predicted = (updated + dt.timedelta(hours=5)).replace(tzinfo=None) + dt.timedelta(minutes=10)
    plan_time = _plan(predicted.hour, predicted.minute)

    season = Season(
        name="Портал",
        start_date=dt.date(2000, 1, 1),
        end_date=dt.date(2100, 12, 31),
    )
    session.add(season)
    await session.flush()

    # Вариант действует во все типы дней: тест не зависит от дня недели запуска.
    variant = ScheduleVariant(
        route_id=1,
        start_time=plan_time,
        season_id=season.id,
        is_for_labor_days=True,
        is_for_saturdays=True,
        is_for_sundays_holydays=True,
    )
    session.add(variant)
    await session.flush()
    session.add(ReferenceSchedule(trip_id=variant.id, station_id=1, time=plan_time))
    session.add(_forecast(1, updated_at=updated, arrival=600))
    await session.commit()

    body = (await client.get(REALTIME_ENDPOINT, params={"windowMinutes": 60})).json()

    item = body["items"][0]
    assert item["plan"] == predicted.hour * 60 + predicted.minute
    assert item["deviation"] == 0
    assert item["status"] == "onTime"


async def test_realtime_skips_stale_and_filters_route(
    client: AsyncClient,
    session: AsyncSession,
    reference: None,
) -> None:
    """Устаревшие прогнозы исключаются, фильтр по маршруту работает."""

    now = dt.datetime.now(dt.UTC)
    session.add_all(
        [
            _forecast(1, updated_at=now - dt.timedelta(hours=3)),
            _forecast(2, updated_at=now - dt.timedelta(minutes=2), route_id=2, subroute_id=200),
        ]
    )
    await session.commit()

    body = (await client.get(REALTIME_ENDPOINT, params={"windowMinutes": 30})).json()
    assert body["available"] is True
    assert body["forecasts"] == 1
    assert body["stale"] == 1

    by_route = (
        await client.get(REALTIME_ENDPOINT, params={"windowMinutes": 30, "routeId": 2})
    ).json()
    assert by_route["forecasts"] == 1
    assert by_route["stale"] == 0
    assert by_route["items"][0]["routeId"] == 2
