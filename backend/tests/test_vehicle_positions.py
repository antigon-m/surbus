"""Тесты сбора истории GPS-наблюдений и REST-эндпоинта ``vehicles-positions``.

Сеть не используется: ответы портала подменяются ``httpx.MockTransport``.
"""

import datetime as dt
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.vehicle_animation import VehicleAnimation
from app.db.models.vehicle_position import VehiclePosition
from app.services.portal import PortalClient
from app.services.portal_sync import CollectionStats, collect_vehicle_positions

pytestmark = pytest.mark.anyio

BASE_URL = "https://portal.example/php/apiRequest.php"
REST_ENDPOINT = "/api/v1/vehicles-positions"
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


def _animation(
    key: int,
    *,
    device_code: str = "dev-1",
    nav_time: str | None = "2026-11-28T12:00:00",
    rid: int = 1,
) -> dict[str, Any]:
    """Собрать одну запись анимации портала."""

    return {
        "key": key,
        "bigJump": False,
        "animPoints": [],
        "gosNum": "А123ВС",
        "garageNum": "7",
        "navTime": nav_time,
        "lat": 61.25,
        "lng": 73.39,
        "speed": 42,
        "dir": 90,
        "rid": rid,
        "srid": 100,
        "rtype": "bus",
        "rnum": str(rid),
        "stateId": 1,
        "lowFloor": True,
        "wifi": False,
        "flags": 0,
        "deviceCode": device_code,
    }


def _animation_handler(*anims: dict[str, Any]) -> Handler:
    """Ответ с одной порцией анимаций на любой ``getVehiclesAnimation.php``."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert _command(request) == "getVehiclesAnimation.php"
        return _ok({"maxkey": max(anim["key"] for anim in anims), "anims": list(anims)})

    return handler


async def test_collect_stores_animations_and_positions(session: AsyncSession) -> None:
    anim = _animation(2)

    async with _client(_animation_handler(anim)) as client:
        stats = await collect_vehicle_positions(session, client, route_ids=[1])

    assert stats.routes == 1
    assert stats.animations == 1
    assert stats.positions == 1

    animation = await session.get(VehicleAnimation, 2)
    assert animation is not None
    assert animation.device_code == "dev-1"
    assert animation.speed == 42

    position = await session.scalar(select(VehiclePosition))
    assert position is not None
    assert position.key == 2
    assert position.device_code == "dev-1"
    assert position.gos_num == "А123ВС"
    assert position.rid == 1
    assert position.rnum == "1"
    assert position.low_floor is True
    assert position.wifi is False
    # SQLite не хранит смещение: ``DateTime(timezone=True)`` возвращает naive UTC.
    assert position.nav_time == dt.datetime(2026, 11, 28, 12, 0)


async def test_collect_is_idempotent(session: AsyncSession) -> None:
    anim = _animation(2)
    handler = _animation_handler(anim)

    async with _client(handler) as client:
        first = await collect_vehicle_positions(session, client, route_ids=[1])
        second = await collect_vehicle_positions(session, client, route_ids=[1])

    assert first.positions == 1
    assert second.positions == 0
    assert await session.scalar(select(func.count()).select_from(VehiclePosition)) == 1
    assert await session.scalar(select(func.count()).select_from(VehicleAnimation)) == 1


async def test_collect_adds_new_observation_for_new_key(session: AsyncSession) -> None:
    async with _client(_animation_handler(_animation(2))) as client:
        await collect_vehicle_positions(session, client, route_ids=[1])

    async with _client(_animation_handler(_animation(3, nav_time="2026-11-28T12:00:30"))) as client:
        stats = await collect_vehicle_positions(session, client, route_ids=[1])

    assert stats.animations == 1
    assert stats.positions == 1
    assert await session.scalar(select(func.count()).select_from(VehiclePosition)) == 2


async def test_collect_replaces_animation_when_key_changes(
    session: AsyncSession,
) -> None:
    """Портал выдаёт новый ``key`` при том же ``navTime`` — строка остаётся одна."""

    async with _client(_animation_handler(_animation(10))) as client:
        first = await collect_vehicle_positions(session, client, route_ids=[1])

    assert first.animations == 1
    assert first.positions == 1

    async with _client(_animation_handler(_animation(11))) as client:
        second = await collect_vehicle_positions(session, client, route_ids=[1])

    assert second.animations == 1
    # Время GPS не изменилось — новой метки истории нет.
    assert second.positions == 0

    keys = sorted(await session.scalars(select(VehicleAnimation.key)))
    assert keys == [11]
    assert await session.scalar(select(func.count()).select_from(VehiclePosition)) == 1


async def test_collect_skips_history_without_device_or_time(session: AsyncSession) -> None:
    without_time = _animation(2, nav_time=None)
    without_device = _animation(3, device_code="")

    async with _client(_animation_handler(without_time, without_device)) as client:
        stats = await collect_vehicle_positions(session, client, route_ids=[1])

    assert stats.animations == 2
    assert stats.positions == 0
    assert await session.scalar(select(func.count()).select_from(VehicleAnimation)) == 2
    assert await session.scalar(select(func.count()).select_from(VehiclePosition)) == 0


async def test_collect_can_skip_history(session: AsyncSession) -> None:
    async with _client(_animation_handler(_animation(2))) as client:
        stats = await collect_vehicle_positions(
            session,
            client,
            route_ids=[1],
            store_history=False,
        )

    assert stats.animations == 1
    assert stats.positions == 0
    assert await session.scalar(select(func.count()).select_from(VehiclePosition)) == 0


async def test_collect_queries_routes_in_batches(session: AsyncSession) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert _command(request) == "getVehiclesAnimation.php"
        calls.append(_payload(request)["data"]["rids"])
        return _ok({"maxkey": 0, "anims": []})

    async with _client(handler) as client:
        stats = await collect_vehicle_positions(
            session,
            client,
            route_ids=[1, 2, 3],
            batch_size=2,
            animation_retention_minutes=0,
        )

    assert stats.routes == 3
    assert calls == ["1,2", "3"]


async def test_collect_falls_back_to_portal_routes_when_db_empty(
    session: AsyncSession,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if _command(request) == "getRoutes.php":
            return _ok([{"id": 5}, {"id": 6}])
        assert _command(request) == "getVehiclesAnimation.php"
        return _ok({"maxkey": 7, "anims": [_animation(7, rid=5)]})

    async with _client(handler) as client:
        stats = await collect_vehicle_positions(
            session,
            client,
            animation_retention_minutes=0,
        )

    assert stats.routes == 2
    assert stats.animations == 1


async def test_collect_prunes_old_animations(session: AsyncSession) -> None:
    session.add(VehicleAnimation(key=1, lat=0.0, lng=0.0, rid=1))
    await session.commit()
    # Сдвигаем старую запись в прошлое, как будто она получена давно.
    record = await session.get(VehicleAnimation, 1)
    assert record is not None
    record.created_at = dt.datetime.now(dt.UTC) - dt.timedelta(hours=2)
    await session.commit()

    async with _client(_animation_handler(_animation(2))) as client:
        stats = await collect_vehicle_positions(
            session,
            client,
            route_ids=[1],
            animation_retention_minutes=30,
        )

    assert stats.animations_pruned == 1
    keys = sorted(await session.scalars(select(VehicleAnimation.key)))
    assert keys == [2]


def test_collection_stats_lines_skip_zero() -> None:
    stats = CollectionStats(routes=2, positions=1)
    assert stats.lines() == ["маршрутов: 2", "новых GPS-меток: 1"]

    assert CollectionStats().lines() == []


@pytest.fixture
async def positions(session: AsyncSession) -> list[VehiclePosition]:
    """Добавить четыре GPS-метки на двух маршрутах и устройствах."""

    items = [
        VehiclePosition(
            key=1,
            device_code="dev-1",
            nav_time=dt.datetime(2026, 11, 28, 10, 0),
            lat=61.0,
            lng=69.0,
            rid=1,
            rnum="1",
        ),
        VehiclePosition(
            key=2,
            device_code="dev-1",
            nav_time=dt.datetime(2026, 11, 28, 11, 0),
            lat=61.1,
            lng=69.1,
            rid=1,
            rnum="1",
            speed=30,
        ),
        VehiclePosition(
            key=3,
            device_code="dev-2",
            nav_time=dt.datetime(2026, 11, 28, 12, 0),
            lat=61.2,
            lng=69.2,
            rid=2,
            rnum="2",
        ),
        VehiclePosition(
            key=4,
            device_code="dev-2",
            nav_time=dt.datetime(2026, 11, 28, 13, 0),
            lat=61.3,
            lng=69.3,
            rid=2,
            rnum="2",
        ),
    ]
    session.add_all(items)
    await session.commit()
    return items


async def test_rest_lists_positions_newest_first(
    client: AsyncClient,
    positions: list[VehiclePosition],
) -> None:
    response = await client.get(REST_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert [item["key"] for item in body] == [4, 3, 2, 1]
    assert body[0]["deviceCode"] == "dev-2"
    assert body[2]["speed"] == 30
    assert body[0]["navTime"] == "2026-11-28T13:00:00"


async def test_rest_filters_by_device_and_route(
    client: AsyncClient,
    positions: list[VehiclePosition],
) -> None:
    by_device = await client.get(REST_ENDPOINT, params={"deviceCode": "dev-1"})
    by_route = await client.get(REST_ENDPOINT, params={"rid": 2})
    by_number = await client.get(REST_ENDPOINT, params={"rnum": "1"})

    assert [item["key"] for item in by_device.json()] == [2, 1]
    assert [item["key"] for item in by_route.json()] == [4, 3]
    assert [item["key"] for item in by_number.json()] == [2, 1]


async def test_rest_filters_by_period(
    client: AsyncClient,
    positions: list[VehiclePosition],
) -> None:
    response = await client.get(
        REST_ENDPOINT,
        params={"since": "2026-11-28T11:00:00", "until": "2026-11-28T13:00:00"},
    )

    assert [item["key"] for item in response.json()] == [4, 3, 2]


async def test_rest_supports_order_and_pagination(
    client: AsyncClient,
    positions: list[VehiclePosition],
) -> None:
    response = await client.get(
        REST_ENDPOINT,
        params={"order": "asc", "skip": 1, "take": 2},
    )

    assert [item["key"] for item in response.json()] == [2, 3]


async def test_rest_rejects_invalid_query(client: AsyncClient) -> None:
    response = await client.get(
        REST_ENDPOINT,
        params={"take": 10_001, "order": "sideways"},
    )

    assert response.status_code == 422


async def test_openapi_documents_positions(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    path = response.json()["paths"][REST_ENDPOINT]["get"]
    assert path["tags"] == ["REST API: Transport portal"]
    assert path["summary"] == "Получить историю GPS-наблюдений транспорта (REST)"
