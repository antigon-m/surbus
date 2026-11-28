"""Тесты команды добавления дорожного события."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.road_event import RoadEvent
from tests.builders import build_command

pytestmark = pytest.mark.anyio

ENDPOINT = "/addRoadEvent.php"


def _data(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": "Дорожные работы",
        "typeId": 1,
        "lat": 61.00417,
        "lng": 69.00194,
        "webUserId": 1,
    }
    payload.update(overrides)
    return payload


async def test_add_road_event(client: AsyncClient, session: AsyncSession) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command("addRoadEvent.php", _data()),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    event_id = payload["data"]
    assert isinstance(event_id, int)

    event = await session.get(RoadEvent, event_id)
    assert event is not None
    assert event.title == "Дорожные работы"
    assert event.type_id == 1
    assert event.lat == 61.00417
    assert event.lng == 69.00194
    assert event.web_user_id == 1


async def test_add_road_event_versioned_path(client: AsyncClient) -> None:
    response = await client.post(
        f"/api/v1{ENDPOINT}",
        json=build_command("addRoadEvent.php", _data()),
    )

    assert response.status_code == 200
    assert response.json()["r"] == "ok"


async def test_add_road_event_creates_separate_rows(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    first = await client.post(
        ENDPOINT,
        json=build_command("addRoadEvent.php", _data(title="Первое")),
    )
    second = await client.post(
        ENDPOINT,
        json=build_command("addRoadEvent.php", _data(title="Второе")),
    )

    assert first.json()["data"] != second.json()["data"]
    events = (await session.scalars(select(RoadEvent))).all()
    assert [event.title for event in events] == ["Первое", "Второе"]


@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 26}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_add_road_event_rejects_invalid_credentials(
    client: AsyncClient,
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command("addRoadEvent.php", _data(), **overrides),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["data"] is None


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(build_command("addRoadEvent.php", _data(title="")), id="empty-title"),
        pytest.param(build_command("addRoadEvent.php", _data(typeId="x")), id="invalid-type"),
        pytest.param(build_command("addRoadEvent.php", _data(lat=91)), id="lat-out-of-range"),
        pytest.param(build_command("addRoadEvent.php", _data(lng=181)), id="lng-out-of-range"),
        pytest.param(
            build_command("addRoadEvent.php", _data(webUserId=None)),
            id="missing-user",
        ),
        pytest.param(
            {
                "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                "ct": 23,
                "cd": "addRoadEvent.php",
                "reg": 86002,
            },
            id="missing-data",
        ),
        pytest.param(build_command("unknownCommand", _data()), id="unknown-command"),
        pytest.param(
            {
                "ct": 23,
                "cd": "addRoadEvent.php",
                "reg": 86002,
                "data": _data(),
            },
            id="missing-token",
        ),
    ],
)
async def test_add_road_event_rejects_invalid_payload(
    client: AsyncClient,
    body: dict[str, Any],
) -> None:
    response = await client.post(ENDPOINT, json=body)

    assert response.status_code == 422


async def test_openapi_documents_road_event_path(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    assert ENDPOINT in paths
    assert "post" in paths[ENDPOINT]
    assert paths[ENDPOINT]["post"]["tags"] == ["Protocol: Road events"]
    assert paths[ENDPOINT]["post"]["summary"] == "Добавить дорожное событие"

    assert f"/api/v1{ENDPOINT}" in paths
