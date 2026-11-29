"""Тесты импорта прогнозов прибытия с транспортного портала.

Сеть не используется: ответы портала подменяются ``httpx.MockTransport``.
"""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.station import Station
from app.db.models.station_forecast import StationForecast
from app.db.models.vehicle_animation import VehicleAnimation
from app.db.models.vehicle_forecast import VehicleForecast
from app.services.forecast_sync import (
    sync_forecasts,
    sync_station_forecasts,
    sync_vehicle_forecasts,
)
from app.services.portal import PortalClient, describe_error

pytestmark = pytest.mark.anyio

BASE_URL = "https://portal.example/php/apiRequest.php"
Handler = Callable[[httpx.Request], httpx.Response]


def _ok(data: Any) -> httpx.Response:
    return httpx.Response(200, json={"r": "ok", "data": data, "reason": None, "message": None})


def _fail() -> httpx.Response:
    return httpx.Response(
        200,
        json={"r": "fail", "data": None, "reason": "boom", "message": "boom"},
    )


def _client(handler: Handler) -> PortalClient:
    return PortalClient(
        url=BASE_URL,
        token="token",
        ct=26,
        reg=86002,
        transport=httpx.MockTransport(handler),
    )


def _payload(request: httpx.Request) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(request.content)
    return body


def _command(request: httpx.Request) -> str:
    return request.url.query.decode()


def _station_forecast_payload(station_id: int) -> dict[str, Any]:
    return {
        "stationId": station_id,
        "deviceCode": "D1",
        "routeId": 5,
        "routeShortName": "А-5",
        "routeName": "Маршрут 5",
        "routeNumber": "5",
        "routeTypeId": 1,
        "subrouteId": 6,
        "lastStation": "Предыдущая",
        "whereGo": "Конечная",
        "arrivalTimeInSec": 120,
        "typeId": 1,
        "vehicleTagIds": [1, 2],
    }


def _old_station_forecast(station_id: int) -> StationForecast:
    return StationForecast(
        station_id=station_id,
        device_code="old",
        route_id=99,
        route_short_name="",
        route_name="",
        route_number="",
        route_type_id=0,
        subroute_id=0,
        last_station="",
        where_go="",
        arrival_time_in_sec=0,
        type_id=1,
        vehicle_tag_ids=[],
    )


async def test_station_forecasts_replace_existing_rows(session: AsyncSession) -> None:
    session.add_all(
        [
            Station(id=1, name="Остановка 1", lat=61.0, lng=73.0),
            Station(id=2, name="Остановка 2", lat=61.1, lng=73.1),
        ]
    )
    session.add(_old_station_forecast(1))
    await session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        sid = _payload(request)["data"]["sid"]
        if sid == 1:
            return _ok([_station_forecast_payload(1)])
        return _ok([])

    async with _client(handler) as client:
        stats = await sync_station_forecasts(session, client, concurrency=2)

    rows = list(await session.scalars(select(StationForecast)))
    assert stats.stations == 2
    assert stats.forecasts == 1
    assert stats.failed == 0
    assert len(rows) == 1

    row = rows[0]
    assert row.station_id == 1
    assert row.device_code == "D1"
    assert row.route_id == 5
    assert row.route_short_name == "А-5"
    assert row.route_number == "5"
    assert row.subroute_id == 6
    assert row.arrival_time_in_sec == 120
    assert row.vehicle_tag_ids == [1, 2]


async def test_station_forecasts_keep_rows_on_portal_failure(session: AsyncSession) -> None:
    session.add(Station(id=1, name="Остановка 1", lat=61.0, lng=73.0))
    session.add(_old_station_forecast(1))
    await session.commit()

    def handler(_request: httpx.Request) -> httpx.Response:
        return _fail()

    async with _client(handler) as client:
        stats = await sync_station_forecasts(session, client, concurrency=1)

    rows = list(await session.scalars(select(StationForecast)))
    assert stats.failed == 1
    assert stats.stations == 0
    assert stats.forecasts == 0
    assert len(rows) == 1
    assert rows[0].device_code == "old"


async def test_vehicle_forecasts_use_animation_devices(session: AsyncSession) -> None:
    session.add(VehicleAnimation(key=1, lat=61.0, lng=73.0, rid=5, device_code="D1"))
    session.add(VehicleAnimation(key=2, lat=61.0, lng=73.0, rid=7, device_code="D2"))
    await session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        assert _command(request) == "getVehicleForecasts.php"
        return _ok(
            [
                {
                    "arrt": 22,
                    "stid": 1,
                    "stname": "Посёлок Звездный",
                    "stdescr": "в сторону центра",
                    "lat": 61.280689,
                    "lng": 73.410043,
                    "dir": -71,
                }
            ]
        )

    async with _client(handler) as client:
        stats = await sync_vehicle_forecasts(session, client, concurrency=2)

    rows = list(await session.scalars(select(VehicleForecast).order_by(VehicleForecast.id)))
    assert stats.vehicles == 2
    assert stats.vehicle_forecasts == 2
    assert stats.failed == 0
    assert {row.device_code for row in rows} == {"D1", "D2"}
    assert rows[0].stid == "1"
    assert rows[0].arrt == 22
    assert rows[0].lat == "61.280689"
    assert rows[0].dir == -71


async def test_sync_forecasts_fills_both_tables(session: AsyncSession) -> None:
    session.add(Station(id=1, name="Остановка 1", lat=61.0, lng=73.0))
    session.add(VehicleAnimation(key=1, lat=61.0, lng=73.0, rid=5, device_code="D1"))
    await session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if _command(request) == "getStationForecasts.php":
            return _ok([_station_forecast_payload(1)])
        return _ok(
            [
                {
                    "arrt": 10,
                    "stid": 1,
                    "stname": "Остановка 1",
                    "stdescr": None,
                    "lat": 61.0,
                    "lng": 73.0,
                    "dir": 0,
                }
            ]
        )

    async with _client(handler) as client:
        stats = await sync_forecasts(session, client, concurrency=2)

    assert stats.stations == 1
    assert stats.forecasts == 1
    assert stats.vehicles == 1
    assert stats.vehicle_forecasts == 1
    assert len(list(await session.scalars(select(StationForecast)))) == 1
    assert len(list(await session.scalars(select(VehicleForecast)))) == 1


def test_describe_error_shows_exception_type() -> None:
    text = describe_error(httpx.ConnectTimeout(""))
    assert "ConnectTimeout" in text


def test_describe_error_shows_cause() -> None:
    exc = httpx.ConnectTimeout("")
    exc.__cause__ = TimeoutError()

    text = describe_error(exc)

    assert "ConnectTimeout" in text
    assert "TimeoutError" in text


async def test_station_forecasts_stop_when_portal_unreachable(session: AsyncSession) -> None:
    session.add_all(
        [Station(id=i, name=f"Остановка {i}", lat=61.0, lng=73.0) for i in range(1, 41)]
    )
    await session.commit()

    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectTimeout("", request=request)

    async with _client(handler) as client:
        stats = await sync_station_forecasts(session, client, concurrency=8)

    # Первый батч (8 * 4 = 32) целиком неудачен — дальше обход прерывается,
    # а пропущенные остановки тоже считаются неудачными.
    assert calls == 32
    assert stats.failed == 40
    assert stats.stations == 0
    assert stats.forecasts == 0
