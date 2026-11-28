"""Тесты команды ``getVehiclesAnimation.php`` и её REST-варианта."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.vehicle_animation import VehicleAnimation
from tests.builders import (
    CONTROLLER_ID,
    build_transport_command,
)

pytestmark = pytest.mark.anyio

ENDPOINT = "/getVehiclesAnimation.php"
COMMAND = "getVehiclesAnimation.php"
REST_ENDPOINT = "/api/v1/vehicles-animation"


def _animation_fields(gos_suffix: str, *, speed: int, rid: int) -> dict[str, object]:
    """Собрать поля анимации для одного транспортного средства."""

    return {
        "big_jump": False,
        "anim_points": [
            {"percent": 0, "dir": 90, "lat": 61.0, "lng": 69.0, "index": "1"},
            {"percent": 100, "dir": 90, "lat": 61.1, "lng": 69.1, "index": "2"},
        ],
        "gos_num": f"А{gos_suffix}",
        "garage_num": f"G{gos_suffix}",
        "nav_time": "2026-11-28T10:00:00",
        "lat": 61.0,
        "lng": 69.0,
        "speed": speed,
        "dir": 90,
        "rid": rid,
        "srid": 1,
        "rtype": "bus",
        "rnum": str(rid),
        "state_id": 1,
        "low_floor": True,
        "wifi": False,
        "flags": 0,
        "device_code": f"D{gos_suffix}",
    }


@pytest.fixture
async def animations(session: AsyncSession) -> list[VehicleAnimation]:
    """Добавить три анимации на двух маршрутах."""

    items = [
        VehicleAnimation(key=1, **_animation_fields("001", speed=40, rid=1)),
        VehicleAnimation(key=2, **_animation_fields("002", speed=60, rid=2)),
        VehicleAnimation(key=3, **_animation_fields("003", speed=20, rid=1)),
    ]
    session.add_all(items)
    await session.commit()
    return items


async def test_lists_animations_ordered_by_key(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(ENDPOINT, json=build_transport_command(COMMAND))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"]["maxkey"] == 3
    items = body["data"]["anims"]
    assert [item["key"] for item in items] == [1, 2, 3]
    first = items[0]
    assert first["bigJump"] is False
    assert first["gosNum"] == "А001"
    assert first["garageNum"] == "G001"
    assert first["animPoints"][0]["index"] == "1"
    assert first["stateId"] == 1
    assert first["lowFloor"] is True
    assert first["deviceCode"] == "D001"


async def test_curk_filters_by_key(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {"curk": 1}),
    )

    assert [item["key"] for item in response.json()["data"]["anims"]] == [2, 3]


async def test_rids_filters_by_route(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {"rids": "1"}),
    )

    assert [item["key"] for item in response.json()["data"]["anims"]] == [1, 3]


async def test_supports_sort_and_pagination(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(
            ENDPOINT[1:],
            {"sort": [{"fieldName": "speed", "isDesc": True}], "skip": 1, "take": 1},
        ),
    )

    assert [item["key"] for item in response.json()["data"]["anims"]] == [1]


async def test_returns_no_auth_for_invalid_token(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, t="invalid"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "no auth"
    assert body["reason"] == "invalid_token"


async def test_returns_denied_for_unknown_controller(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, ct=CONTROLLER_ID),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "denied"
    assert body["reason"] == "unknown_controller"


async def test_rejects_invalid_rids(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {"rids": "1,abc"}),
    )

    assert response.status_code == 422


async def test_rejects_too_large_take(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {"take": 5000}),
    )

    assert response.status_code == 422


async def test_rest_lists_animations(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.get(REST_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert body["maxkey"] == 3
    assert [item["key"] for item in body["anims"]] == [1, 2, 3]
    assert body["anims"][0]["deviceCode"] == "D001"


async def test_rest_supports_filters_and_sort(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.get(
        REST_ENDPOINT,
        params={"rids": "1", "sort": "speed", "order": "desc", "take": 1},
    )

    assert response.status_code == 200
    assert [item["key"] for item in response.json()["anims"]] == [1]


async def test_rest_supports_curk(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.get(REST_ENDPOINT, params={"curk": 2})

    assert [item["key"] for item in response.json()["anims"]] == [3]


async def test_rest_rejects_invalid_rids(
    client: AsyncClient,
    animations: list[VehicleAnimation],
) -> None:
    response = await client.get(REST_ENDPOINT, params={"rids": "1,abc"})

    assert response.status_code == 422


async def test_openapi_documents_animation(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in ("/getVehiclesAnimation.php", "/api/v1/getVehiclesAnimation.php"):
        assert path in paths
        assert "post" in paths[path]

    assert paths["/getVehiclesAnimation.php"]["post"]["tags"] == ["Protocol: Transport portal"]
    assert (
        paths["/getVehiclesAnimation.php"]["post"]["summary"]
        == "Получить анимацию движения транспорта"
    )

    assert REST_ENDPOINT in paths
    assert "get" in paths[REST_ENDPOINT]
    assert paths[REST_ENDPOINT]["get"]["tags"] == ["REST API: Transport portal"]
    assert paths[REST_ENDPOINT]["get"]["summary"] == "Получить анимацию движения транспорта (REST)"
