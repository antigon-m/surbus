"""Тесты эндпоинтов контроллера транспортного портала."""

import datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.station_forecast import StationForecast
from app.db.models.station_schedule import StationSchedule
from app.db.models.vehicle_forecast import VehicleForecast
from tests.builders import build_transport_command

pytestmark = pytest.mark.anyio

VEHICLE_ENDPOINT = "/getVehicleForecasts.php"
STATION_ENDPOINT = "/getStationForecasts.php"
SCHEDULE_ENDPOINT = "/getStationSchedules.php"

SCHEDULE_DATE = datetime.date(2026, 11, 28)


@pytest.fixture
async def vehicle_forecasts(session: AsyncSession) -> list[VehicleForecast]:
    """Добавить прогнозы для двух навигационных устройств."""

    items = [
        VehicleForecast(
            device_code="A1",
            arrt=120,
            stid="s1",
            stname="Остановка 1",
            stdescr="Описание остановки",
            lat="61.00417",
            lng="69.00194",
            dir=1,
        ),
        VehicleForecast(
            device_code="A1",
            arrt=60,
            stid="s2",
            stname="Остановка 2",
            stdescr=None,
            lat="61.00500",
            lng="69.00200",
            dir=1,
        ),
        VehicleForecast(
            device_code="B2",
            arrt=30,
            stid="s3",
            stname="Остановка 3",
            stdescr=None,
            lat="61.00600",
            lng="69.00300",
            dir=2,
        ),
    ]
    session.add_all(items)
    await session.commit()
    return items


@pytest.fixture
async def station_forecasts(session: AsyncSession) -> list[StationForecast]:
    """Добавить прогнозы для двух остановок."""

    items = [
        StationForecast(
            station_id=10,
            device_code="A1",
            route_id=5,
            route_short_name="5к",
            route_name="Маршрут 5",
            route_number="5",
            route_type_id=1,
            subroute_id=1,
            last_station="Улица Мира",
            where_go="В центр",
            arrival_time_in_sec=90,
            type_id=1,
            vehicle_tag_ids=[1, 2],
        ),
        StationForecast(
            station_id=10,
            device_code="B2",
            route_id=7,
            route_short_name="7",
            route_name="Маршрут 7",
            route_number="7",
            route_type_id=2,
            subroute_id=3,
            last_station="Конечная",
            where_go="На окраину",
            arrival_time_in_sec=45,
            type_id=2,
            vehicle_tag_ids=[3],
        ),
        StationForecast(
            station_id=20,
            device_code="C3",
            route_id=9,
            route_short_name="9",
            route_name="Маршрут 9",
            route_number="9",
            route_type_id=1,
            subroute_id=1,
            last_station="Вокзал",
            where_go="В центр",
            arrival_time_in_sec=10,
            type_id=1,
            vehicle_tag_ids=[],
        ),
    ]
    session.add_all(items)
    await session.commit()
    return items


@pytest.fixture
async def station_schedules(session: AsyncSession) -> list[StationSchedule]:
    """Добавить расписание остановки на дату и элементы других дат."""

    items = [
        StationSchedule(
            schedule_element_id=100,
            station_id=10,
            route_id=5,
            date=SCHEDULE_DATE,
            time="08:15",
            ord=1,
        ),
        StationSchedule(
            schedule_element_id=101,
            station_id=10,
            route_id=5,
            date=SCHEDULE_DATE,
            time="07:45",
            ord=2,
        ),
        StationSchedule(
            schedule_element_id=102,
            station_id=10,
            route_id=6,
            date=SCHEDULE_DATE,
            time="09:00",
            ord=1,
        ),
    ]
    session.add_all(items)
    await session.commit()
    return items


async def test_returns_forecasts_for_device(
    client: AsyncClient,
    vehicle_forecasts: list[VehicleForecast],
) -> None:
    response = await client.post(
        VEHICLE_ENDPOINT,
        json=build_transport_command("getVehicleForecasts.php", {"deviceCode": "A1"}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert payload["reason"] is None
    assert payload["message"] is None
    assert [item["stid"] for item in payload["data"]] == ["s2", "s1"]
    assert payload["data"][1] == {
        "arrt": 120,
        "stid": "s1",
        "stname": "Остановка 1",
        "stdescr": "Описание остановки",
        "lat": "61.00417",
        "lng": "69.00194",
        "dir": 1,
    }


async def test_returns_all_forecasts_without_device_code(
    client: AsyncClient,
    vehicle_forecasts: list[VehicleForecast],
) -> None:
    response = await client.post(
        VEHICLE_ENDPOINT,
        json=build_transport_command("getVehicleForecasts.php", {}),
    )

    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["stid"] for item in payload["data"]] == ["s3", "s2", "s1"]


async def test_vehicle_forecasts_versioned_path_is_available(
    client: AsyncClient,
    vehicle_forecasts: list[VehicleForecast],
) -> None:
    response = await client.post(
        "/api/v1/getVehicleForecasts.php",
        json=build_transport_command("getVehicleForecasts.php", {"deviceCode": "B2"}),
    )

    assert response.status_code == 200
    assert [item["stid"] for item in response.json()["data"]] == ["s3"]


async def test_returns_forecasts_for_station(
    client: AsyncClient,
    station_forecasts: list[StationForecast],
) -> None:
    response = await client.post(
        STATION_ENDPOINT,
        json=build_transport_command("getStationForecasts.php", {"sid": 10}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["deviceCode"] for item in payload["data"]] == ["B2", "A1"]
    assert payload["data"][0] == {
        "stationId": 10,
        "deviceCode": "B2",
        "routeId": 7,
        "routeShortName": "7",
        "routeName": "Маршрут 7",
        "routeNumber": "7",
        "routeTypeId": 2,
        "subrouteId": 3,
        "lastStation": "Конечная",
        "whereGo": "На окраину",
        "arrivalTimeInSec": 45,
        "typeId": 2,
        "vehicleTagIds": [3],
    }


async def test_returns_all_station_forecasts_without_sid(
    client: AsyncClient,
    station_forecasts: list[StationForecast],
) -> None:
    response = await client.post(
        STATION_ENDPOINT,
        json=build_transport_command("getStationForecasts.php", {}),
    )

    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["deviceCode"] for item in payload["data"]] == ["C3", "B2", "A1"]


async def test_returns_schedules_for_station(
    client: AsyncClient,
    station_schedules: list[StationSchedule],
) -> None:
    response = await client.post(
        SCHEDULE_ENDPOINT,
        json=build_transport_command(
            "getStationSchedules.php",
            {"sid": 10, "date": SCHEDULE_DATE.isoformat(), "rid": 5},
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["scheduleElementId"] for item in payload["data"]] == [101, 100]
    assert payload["data"][0] == {
        "id": station_schedules[1].id,
        "scheduleElementId": 101,
        "stationId": 10,
        "time": "07:45",
        "ord": 2,
    }


@pytest.mark.parametrize(
    ("endpoint", "command", "data"),
    [
        (VEHICLE_ENDPOINT, "getVehicleForecasts.php", {"deviceCode": "A1"}),
        (STATION_ENDPOINT, "getStationForecasts.php", {"sid": 10}),
        (
            SCHEDULE_ENDPOINT,
            "getStationSchedules.php",
            {"sid": 10, "date": SCHEDULE_DATE.isoformat(), "rid": 5},
        ),
    ],
)
@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 23}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_rejects_invalid_credentials(
    client: AsyncClient,
    vehicle_forecasts: list[VehicleForecast],
    station_forecasts: list[StationForecast],
    station_schedules: list[StationSchedule],
    endpoint: str,
    command: str,
    data: dict[str, Any],
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        endpoint,
        json=build_transport_command(command, data, **overrides),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["data"] is None


@pytest.mark.parametrize(
    ("endpoint", "body"),
    [
        pytest.param(
            VEHICLE_ENDPOINT,
            {"ct": 26, "cd": "getVehicleForecasts.php", "reg": 86002},
            id="missing-token",
        ),
        pytest.param(
            VEHICLE_ENDPOINT,
            build_transport_command("unknownCommand", {"deviceCode": "A1"}),
            id="unknown-command",
        ),
        pytest.param(
            SCHEDULE_ENDPOINT,
            build_transport_command(
                "getStationSchedules.php",
                {"sid": 10, "rid": 5},
            ),
            id="missing-schedule-date",
        ),
        pytest.param(
            SCHEDULE_ENDPOINT,
            build_transport_command(
                "getStationSchedules.php",
                {"sid": 10, "date": "not-a-date", "rid": 5},
            ),
            id="invalid-schedule-date",
        ),
    ],
)
async def test_rejects_invalid_payload(
    client: AsyncClient,
    vehicle_forecasts: list[VehicleForecast],
    station_schedules: list[StationSchedule],
    endpoint: str,
    body: dict[str, Any],
) -> None:
    response = await client.post(endpoint, json=body)

    assert response.status_code == 422


async def test_rest_vehicle_forecasts(
    client: AsyncClient,
    vehicle_forecasts: list[VehicleForecast],
) -> None:
    response = await client.get(
        "/api/v1/vehicle-forecasts",
        params={"deviceCode": "A1"},
    )

    assert response.status_code == 200
    assert [item["stid"] for item in response.json()] == ["s2", "s1"]


async def test_rest_station_forecasts(
    client: AsyncClient,
    station_forecasts: list[StationForecast],
) -> None:
    response = await client.get("/api/v1/station-forecasts", params={"sid": 10})

    assert response.status_code == 200
    payload = response.json()
    assert [item["deviceCode"] for item in payload] == ["B2", "A1"]
    assert payload[0]["vehicleTagIds"] == [3]


async def test_rest_station_schedules(
    client: AsyncClient,
    station_schedules: list[StationSchedule],
) -> None:
    response = await client.get(
        "/api/v1/station-schedules",
        params={"sid": 10, "date": SCHEDULE_DATE.isoformat(), "rid": 5},
    )

    assert response.status_code == 200
    assert [item["scheduleElementId"] for item in response.json()] == [101, 100]


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"date": SCHEDULE_DATE.isoformat(), "rid": 5}, id="missing-sid"),
        pytest.param({"sid": 10, "rid": 5}, id="missing-date"),
        pytest.param({"sid": 10, "date": "not-a-date", "rid": 5}, id="invalid-date"),
    ],
)
async def test_rest_rejects_invalid_schedule_query(
    client: AsyncClient,
    station_schedules: list[StationSchedule],
    params: dict[str, Any],
) -> None:
    response = await client.get("/api/v1/station-schedules", params=params)

    assert response.status_code == 422


async def test_openapi_documents_transport_portal_paths(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (
        VEHICLE_ENDPOINT,
        STATION_ENDPOINT,
        SCHEDULE_ENDPOINT,
        f"/api/v1{VEHICLE_ENDPOINT}",
        f"/api/v1{STATION_ENDPOINT}",
        f"/api/v1{SCHEDULE_ENDPOINT}",
    ):
        assert path in paths
        assert "post" in paths[path]

    for path in (
        "/api/v1/vehicle-forecasts",
        "/api/v1/station-forecasts",
        "/api/v1/station-schedules",
    ):
        assert path in paths
        assert "get" in paths[path]
