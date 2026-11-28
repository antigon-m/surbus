"""Тесты команды ``getVehicleInfo.php`` и её REST-варианта."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.route import Route
from app.db.models.vehicle_animation import VehicleAnimation
from tests.builders import build_transport_command

pytestmark = pytest.mark.anyio

ENDPOINT = "/getVehicleInfo.php"
COMMAND = "getVehicleInfo.php"
REST_ENDPOINT = "/api/v1/vehicles/D100"


@pytest.fixture
async def route(session: AsyncSession) -> Route:
    """Добавить маршрут для карточки ТС."""

    item = Route(
        name="Центр — Вокзал",
        number="5",
        route_type_id=1,
        short_name="Центр",
        from_station="Центр",
        to_station="Вокзал",
        type="bus",
        route_regular_type_id=1,
        is_active=1,
        length=12.5,
        duration=45.0,
        company_name="Сургуттранс",
        price=35.0,
        tags={},
    )
    session.add(item)
    await session.commit()
    return item


def _animation(*, key: int, rid: int, speed: int, gos_num: str) -> VehicleAnimation:
    """Собрать запись анимации для одного ТС."""

    return VehicleAnimation(
        key=key,
        big_jump=False,
        anim_points=[],
        gos_num=gos_num,
        garage_num="G100",
        nav_time="2026-11-28T10:00:00",
        lat=61.25,
        lng=73.4,
        speed=speed,
        dir=90,
        rid=rid,
        srid=7,
        rtype="bus",
        rnum="5",
        state_id=2,
        low_floor=True,
        wifi=True,
        flags=0,
        device_code="D100",
    )


@pytest.fixture
async def vehicle(session: AsyncSession, route: Route) -> Route:
    """Добавить два замера одного ТС; берётся последний по ``key``."""

    session.add_all(
        [
            _animation(key=1, rid=route.id, speed=20, gos_num="А100"),
            _animation(key=2, rid=route.id, speed=45, gos_num="А100"),
        ]
    )
    await session.commit()
    return route


async def test_get_vehicle_info_returns_latest_snapshot(
    client: AsyncClient, vehicle: Route
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {"deviceCode": "D100"}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    data = body["data"]
    assert data["deviceCode"] == "D100"
    assert data["gosNum"] == "А100"
    assert data["speed"] == 45
    assert data["stateId"] == 2
    assert data["route"]["number"] == "5"
    assert data["route"]["shortName"] == "Центр"


async def test_get_vehicle_info_unknown_returns_empty(client: AsyncClient) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {"deviceCode": "missing"}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"] is None


async def test_get_vehicle_info_requires_device_code(client: AsyncClient) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {}),
    )

    assert response.status_code == 422


async def test_get_vehicle_info_rejects_invalid_token(client: AsyncClient) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_transport_command(COMMAND, {"deviceCode": "D100"}, t="invalid"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "no auth"
    assert body["reason"] == "invalid_token"


async def test_rest_vehicle_info(client: AsyncClient, vehicle: Route) -> None:
    response = await client.get(REST_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert body["deviceCode"] == "D100"
    assert body["route"]["name"] == "Центр — Вокзал"


async def test_rest_vehicle_info_returns_404(client: AsyncClient) -> None:
    response = await client.get("/api/v1/vehicles/missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "Транспортное средство не найдено."


async def test_openapi_documents_vehicle_info(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (ENDPOINT, f"/api/v1{ENDPOINT}"):
        assert path in paths
        assert "post" in paths[path]

    assert paths[ENDPOINT]["post"]["tags"] == ["Protocol: Transport portal"]
    assert paths["/api/v1/vehicles/{device_code}"]["get"]["tags"] == ["REST API: Transport portal"]
