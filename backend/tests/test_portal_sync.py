"""Тесты синхронизации с транспортным порталом.

Сеть не используется: ответы портала подменяются ``httpx.MockTransport``.
"""

import datetime as dt
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.news import News
from app.db.models.region import Region
from app.db.models.route import Route, RoutePoint, RouteStation, RouteSubroute, StationRoute
from app.db.models.station import Station
from app.db.models.tag import Tag
from app.db.models.vehicle_animation import VehicleAnimation
from app.services.portal import PortalClient, PortalError
from app.services.portal_sync import (
    NEWS_TAG_ENTITY_TYPE_ID,
    SyncStats,
    sync_animation,
    sync_news,
    sync_regions,
    sync_routes,
    sync_station_routes,
    sync_stations,
)

pytestmark = pytest.mark.anyio

BASE_URL = "https://portal.example/php/apiRequest.php"
Handler = Callable[[httpx.Request], httpx.Response]


def _ok(data: Any) -> httpx.Response:
    return httpx.Response(200, json={"r": "ok", "data": data, "reason": None, "message": None})


def _client(handler: Handler) -> PortalClient:
    return PortalClient(
        url=BASE_URL,
        token="token",
        ct=26,
        reg=86002,
        transport=httpx.MockTransport(handler),
    )


def _command(request: httpx.Request) -> str:
    return request.url.query.decode()


def _payload(request: httpx.Request) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(request.content)
    return body


async def test_client_sends_protocol_envelope() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["command"] = _command(request)
        captured["payload"] = _payload(request)
        return _ok([{"id": 1}])

    async with _client(handler) as client:
        data = await client.call("getRegions.php", {})

    assert captured["command"] == "getRegions.php"
    assert captured["payload"] == {
        "t": "token",
        "ct": 26,
        "cd": "getRegions.php",
        "reg": 86002,
        "data": {},
    }
    assert data == [{"id": 1}]


async def test_client_raises_on_failure_result() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"r": "denied", "reason": "no auth", "message": "Нет доступа", "data": None},
        )

    async with _client(handler) as client:
        with pytest.raises(PortalError) as error:
            await client.call("getRoutes.php", {})

    assert error.value.reason == "no auth"
    assert "Нет доступа" in str(error.value)


_REGIONS = [{"id": 86002, "name": "Сургут", "lat": 61.25, "lng": 73.39, "zoom": 12}]

_STATIONS = [
    {
        "id": 10,
        "name": "Вокзал",
        "description": " ",
        "adress": "улица Мира, 1",
        "direction": 90,
        "lat": 61.0,
        "lng": 69.0,
        "shortname": "Вокзал",
        "tags": [],
    },
    {
        "id": 20,
        "name": "Центр",
        "description": "в сторону центра",
        "adress": "",
        "direction": -10,
        "lat": 61.1,
        "lng": 69.1,
        "shortname": "",
        "tags": [],
    },
]

_ROUTES = [
    {
        "id": 1,
        "name": "Маршрут №1",
        "number": "1",
        "routeTypeId": 1,
        "shortName": "А-1",
        "fromStation": "Вокзал",
        "toStation": "Центр",
        "tags": [],
        "companyName": None,
        "price": None,
    }
]

_ROUTE_DETAIL = {
    "id": 1,
    "name": "Маршрут №1",
    "number": "1",
    "shortName": "А-1",
    "fromStation": "Вокзал",
    "toStation": "Центр",
    "type": "А",
    "companyName": "Перевозчик",
    "price": 30.0,
    "subroutes": [
        {
            "id": 100,
            "name": "Прямой",
            "points": [{"lat": 61.0, "lng": 69.0}, {"lat": 61.1, "lng": 69.1}],
            "stations": [
                {
                    "id": 10,
                    "name": "Вокзал",
                    "description": "Начало",
                    "lat": 61.0,
                    "lng": 69.0,
                    "direction": 90,
                },
                {
                    "id": 20,
                    "name": "Центр",
                    "description": "Конец",
                    "lat": 61.1,
                    "lng": 69.1,
                    "direction": -10,
                },
            ],
        }
    ],
}

_STATION_ROUTE = {
    "id": 1,
    "name": "Маршрут №1",
    "number": "1",
    "shortName": "А-1",
    "routeTypeId": 1,
    "isActive": 1,
    "length": 12.5,
    "duration": 40.0,
    "note": "",
    "companyName": "Перевозчик",
}


def _reference_handler(request: httpx.Request) -> httpx.Response:
    command = _command(request)
    data = _payload(request)["data"]
    if command == "getRegions.php":
        return _ok(_REGIONS)
    if command == "getStations.php":
        return _ok(_STATIONS)
    if command == "getRoutes.php":
        return _ok(_ROUTES)
    if command == "getRouteById.php":
        return _ok(_ROUTE_DETAIL if data.get("id") == 1 else {})
    if command == "getStationRoutes.php":
        return _ok([_STATION_ROUTE] if data.get("sid") == 10 else [])
    raise AssertionError(f"Неожиданная команда: {command}")


async def test_sync_reference_populates_database(session: AsyncSession) -> None:
    async with _client(_reference_handler) as client:
        assert await sync_regions(session, client) == 1
        assert await sync_stations(session, client) == 2
        routes = await sync_routes(session, client)
        links = await sync_station_routes(session, client)

    assert routes.routes == 1
    assert routes.subroutes == 1
    assert routes.route_points == 2
    assert routes.route_stations == 2
    assert links.station_routes == 1

    region = await session.get(Region, 86002)
    assert region is not None
    assert region.name == "Сургут"

    station = await session.get(Station, 10)
    assert station is not None
    assert station.address == "улица Мира, 1"
    assert station.short_name == "Вокзал"
    assert station.description is None

    route = await session.get(Route, 1)
    assert route is not None
    assert route.type == "А"
    assert route.company_name == "Перевозчик"
    assert route.price == 30.0
    assert route.tags == []
    assert route.is_active == 1
    assert route.length == 12.5

    subroute = await session.get(RouteSubroute, 100)
    assert subroute is not None
    assert subroute.route_id == 1

    points = list(await session.scalars(select(RoutePoint).where(RoutePoint.subroute_id == 100)))
    assert len(points) == 2

    route_stations = list(
        await session.scalars(select(RouteStation).where(RouteStation.subroute_id == 100))
    )
    assert [item.name for item in route_stations] == ["Вокзал", "Центр"]

    links_in_db = list(await session.scalars(select(StationRoute)))
    assert [(item.station_id, item.route_id) for item in links_in_db] == [(10, 1)]


async def test_sync_routes_is_idempotent(session: AsyncSession) -> None:
    async with _client(_reference_handler) as client:
        await sync_routes(session, client)
        await sync_routes(session, client)

    subroutes = list(await session.scalars(select(RouteSubroute)))
    points = list(await session.scalars(select(RoutePoint)))
    stations = list(await session.scalars(select(RouteStation)))

    assert [item.id for item in subroutes] == [100]
    assert len(points) == 2
    assert len(stations) == 2


_ANIMATIONS = {
    "maxkey": 3,
    "anims": [
        {
            "key": 2,
            "bigJump": False,
            "animPoints": [{"percent": 10, "dir": 90, "lat": 61.0, "lng": 69.0, "index": "1"}],
            "gosNum": "А123ВС",
            "garageNum": "7",
            "navTime": "2026-11-28T12:00:00",
            "lat": 61.0,
            "lng": 69.0,
            "speed": 42,
            "dir": 90,
            "rid": 1,
            "srid": 100,
            "rtype": "А",
            "rnum": "1",
            "stateId": 1,
            "lowFloor": True,
            "wifi": False,
            "flags": 0,
            "deviceCode": "dev-1",
        },
        {
            "key": 3,
            "bigJump": True,
            "animPoints": [],
            "gosNum": None,
            "garageNum": None,
            "navTime": None,
            "lat": 61.2,
            "lng": 69.2,
            "speed": 0,
            "dir": 0,
            "rid": 1,
            "srid": 100,
            "rtype": None,
            "rnum": None,
            "stateId": 2,
            "lowFloor": False,
            "wifi": True,
            "flags": 1,
            "deviceCode": "dev-2",
        },
    ],
}


async def test_sync_animation_upserts_and_prunes(session: AsyncSession) -> None:
    session.add(VehicleAnimation(key=1, lat=0.0, lng=0.0, rid=1))
    await session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        command = _command(request)
        if command == "getRoutes.php":
            return _ok(_ROUTES)
        if command == "getVehiclesAnimation.php":
            return _ok(_ANIMATIONS)
        raise AssertionError(f"Неожиданная команда: {command}")

    async with _client(handler) as client:
        stats = await sync_animation(session, client)

    assert stats.animations == 2
    assert stats.animations_removed == 1

    keys = sorted(await session.scalars(select(VehicleAnimation.key)))
    assert keys == [2, 3]

    record = await session.get(VehicleAnimation, 2)
    assert record is not None
    assert record.gos_num == "А123ВС"
    assert record.device_code == "dev-1"
    assert record.speed == 42
    assert record.anim_points[0]["percent"] == 10


async def test_sync_animation_replaces_row_when_key_changes(
    session: AsyncSession,
) -> None:
    """Портал меняет ``key`` при том же ``navTime`` — строка борта остаётся одна."""

    base = dict(_ANIMATIONS["anims"][0])  # dev-1, navTime задан
    payloads = iter(
        [
            {"maxkey": 2, "anims": [base]},
            {"maxkey": 9, "anims": [{**base, "key": 9}]},
        ]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        command = _command(request)
        if command == "getRoutes.php":
            return _ok(_ROUTES)
        assert command == "getVehiclesAnimation.php"
        return _ok(next(payloads))

    async with _client(handler) as client:
        await sync_animation(session, client)
        stats = await sync_animation(session, client)

    assert stats.animations == 1
    # Замена строки устройства не считается очисткой устаревших анимаций.
    assert stats.animations_removed == 0
    keys = sorted(await session.scalars(select(VehicleAnimation.key)))
    assert keys == [9]


_NEWS = [
    {
        "id": 6,
        "title": "Новая маршрутная сеть",
        "contentHtml": "<p>Текст</p>",
        "startShowTimeUtc": "2023-05-18T08:30:00",
        "tags": [{"id": 1001, "name": "Маршрутная Сеть", "symbols": "МС"}],
    }
]


async def test_sync_news_links_tags(session: AsyncSession) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert _command(request) == "getNews.php"
        return _ok(_NEWS)

    async with _client(handler) as client:
        assert await sync_news(session, client) == 1

    news = await session.scalar(select(News).options(selectinload(News.tags)).where(News.id == 6))
    assert news is not None
    assert news.content_html == "<p>Текст</p>"
    # SQLite не хранит смещение: ``DateTime(timezone=True)`` возвращает naive UTC.
    assert news.start_show_time_utc == dt.datetime(2023, 5, 18, 8, 30)
    assert [tag.name for tag in news.tags] == ["Маршрутная Сеть"]

    tag = await session.get(Tag, 1001)
    assert tag is not None
    assert tag.for_entity_type_id == NEWS_TAG_ENTITY_TYPE_ID


async def test_sync_news_reuses_shared_tag(session: AsyncSession) -> None:
    """Один и тот же тег в нескольких новостях не должен вставляться дважды."""

    shared = {"id": 1001, "name": "Маршрутная Сеть", "symbols": "МС"}
    payload = [
        {
            "id": 7,
            "title": "Первая",
            "contentHtml": "",
            "startShowTimeUtc": None,
            "tags": [shared],
        },
        {
            "id": 8,
            "title": "Вторая",
            "contentHtml": "",
            "startShowTimeUtc": None,
            "tags": [dict(shared)],
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        assert _command(request) == "getNews.php"
        return _ok(payload)

    async with _client(handler) as client:
        assert await sync_news(session, client) == 2

    news_rows = {
        item.id: item
        for item in await session.scalars(
            select(News).options(selectinload(News.tags)).where(News.id.in_([7, 8]))
        )
    }
    assert [tag.name for tag in news_rows[7].tags] == ["Маршрутная Сеть"]
    assert [tag.name for tag in news_rows[8].tags] == ["Маршрутная Сеть"]
    assert len(list(await session.scalars(select(Tag)))) == 1


async def test_sync_station_routes_shares_pending_route(session: AsyncSession) -> None:
    """Маршрут, добавленный в сессию без commit, не должен вставляться дважды."""

    stations = [10, 20]

    def handler(request: httpx.Request) -> httpx.Response:
        if _command(request) == "getStations.php":
            return _ok(_STATIONS)
        if _command(request) == "getStationRoutes.php":
            sid = _payload(request)["data"].get("sid")
            return _ok([_STATION_ROUTE] if sid in stations else [])
        raise AssertionError(f"Неожиданная команда: {_command(request)}")

    async with _client(handler) as client:
        await sync_stations(session, client)
        stats = await sync_station_routes(session, client)

    assert stats.station_routes == 2
    assert len(list(await session.scalars(select(Route)))) == 1
    links = sorted(
        (item.station_id, item.route_id) for item in await session.scalars(select(StationRoute))
    )
    assert links == [(10, 1), (20, 1)]


def test_sync_stats_lines_skip_zero() -> None:
    stats = SyncStats(regions=2)
    assert stats.lines() == ["регионов: 2"]

    assert SyncStats().lines() == []
