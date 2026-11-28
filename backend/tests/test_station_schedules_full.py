"""Тесты команды полного расписания остановки.

Покрывают команду ``getStationSchedulesFull.php`` и REST-аналог
``/api/v1/station-schedules/full``.
"""

import datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.station_schedule import StationSchedulesFull
from tests.builders import build_transport_command

pytestmark = pytest.mark.anyio

ENDPOINT = "/getStationSchedulesFull.php"
REST_ENDPOINT = "/api/v1/station-schedules/full"

SCHEDULE_DATE = datetime.date(2026, 11, 28)


@pytest.fixture
async def full_schedule(session: AsyncSession) -> StationSchedulesFull:
    """Добавить полное расписание остановки в представлении ``byTrips``."""

    item = StationSchedulesFull(
        station_id=10,
        route_type="bus",
        route_number="1",
        date=SCHEDULE_DATE,
        payload={
            "type": "byTrips",
            "points": [{"time": "08:15", "ord": 1}],
            "intervals": [],
        },
    )
    session.add(item)
    await session.commit()
    return item


def _data(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "sid": 10,
        "rtype": "bus",
        "rnum": "1",
        "date": SCHEDULE_DATE.isoformat(),
    }
    payload.update(overrides)
    return payload


async def test_get_station_schedules_full(
    client: AsyncClient,
    full_schedule: StationSchedulesFull,
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command("getStationSchedulesFull.php", _data()),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"]["type"] == "byTrips"
    assert body["data"]["points"] == [{"time": "08:15", "ord": 1}]
    assert body["data"]["intervals"] == []


async def test_get_station_schedules_full_returns_default(
    client: AsyncClient,
    full_schedule: StationSchedulesFull,
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command("getStationSchedulesFull.php", _data(sid=9999)),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"] == {"type": "byIntervals", "points": [], "intervals": []}


@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 23}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_station_schedules_full_rejects_invalid_credentials(
    client: AsyncClient,
    full_schedule: StationSchedulesFull,
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command("getStationSchedulesFull.php", _data(), **overrides),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == result
    assert body["reason"] == reason


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({"rtype": "bus", "rnum": "1"}, id="missing-sid"),
        pytest.param({"sid": 10, "rnum": "1"}, id="missing-rtype"),
        pytest.param({"sid": 10, "rtype": "bus"}, id="missing-rnum"),
    ],
)
async def test_station_schedules_full_rejects_invalid_payload(
    client: AsyncClient,
    full_schedule: StationSchedulesFull,
    payload: dict[str, Any],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command("getStationSchedulesFull.php", payload),
    )

    assert response.status_code == 422


async def test_rest_station_schedules_full(
    client: AsyncClient,
    full_schedule: StationSchedulesFull,
) -> None:
    response = await client.get(
        REST_ENDPOINT,
        params={
            "sid": 10,
            "rtype": "bus",
            "rnum": "1",
            "date": SCHEDULE_DATE.isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json()["type"] == "byTrips"


async def test_rest_station_schedules_full_returns_default(
    client: AsyncClient,
    full_schedule: StationSchedulesFull,
) -> None:
    response = await client.get(
        REST_ENDPOINT,
        params={"sid": 9999, "rtype": "bus", "rnum": "1"},
    )

    assert response.status_code == 200
    assert response.json() == {"type": "byIntervals", "points": [], "intervals": []}


async def test_rest_station_schedules_full_requires_route_type(
    client: AsyncClient,
    full_schedule: StationSchedulesFull,
) -> None:
    response = await client.get(REST_ENDPOINT, params={"sid": 10, "rnum": "1"})

    assert response.status_code == 422


async def test_openapi_documents_full_schedule(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    assert ENDPOINT in paths
    assert paths[ENDPOINT]["post"]["tags"] == ["Protocol: Transport portal"]
    assert paths[ENDPOINT]["post"]["summary"] == "Получить полное расписание остановки"

    assert REST_ENDPOINT in paths
    assert paths[REST_ENDPOINT]["get"]["tags"] == ["REST API: Transport portal"]
    assert paths[REST_ENDPOINT]["get"]["summary"] == "Получить полное расписание остановки (REST)"
