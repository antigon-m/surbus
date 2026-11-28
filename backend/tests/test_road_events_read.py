"""Тесты чтения дорожных событий и их справочника.

Покрывают команды ``getRoadEvents.php``, ``getRoadEventTypes.php`` и REST-ресурсы
``/api/v1/road-events``, ``/api/v1/road-event-types``.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.road_event import RoadEvent, RoadEventStatus, RoadEventType
from tests.builders import build_command

pytestmark = pytest.mark.anyio

EVENTS_ENDPOINT = "/getRoadEvents.php"
TYPES_ENDPOINT = "/getRoadEventTypes.php"

REST_EVENTS_ENDPOINT = "/api/v1/road-events"
REST_TYPES_ENDPOINT = "/api/v1/road-event-types"

EVENT_CREATED_AT = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


@pytest.fixture
async def event_type(session: AsyncSession) -> RoadEventType:
    """Добавить тип дорожного события."""

    item = RoadEventType(name="Дорожные работы", icon_name="works")
    session.add(item)
    await session.commit()
    return item


@pytest.fixture
async def event_status(session: AsyncSession) -> RoadEventStatus:
    """Добавить статус дорожного события."""

    item = RoadEventStatus(name="Активно", is_default=True, is_hidden=False)
    session.add(item)
    await session.commit()
    return item


@pytest.fixture
async def events(
    session: AsyncSession,
    event_type: RoadEventType,
    event_status: RoadEventStatus,
) -> list[RoadEvent]:
    """Добавить два события: с типом и статусом, и без статуса."""

    first = RoadEvent(
        title="Ремонт перекрёстка",
        type_id=event_type.id,
        status_id=event_status.id,
        lat=61.00417,
        lng=69.00194,
        web_user_id=1,
        created_at=EVENT_CREATED_AT,
    )
    second = RoadEvent(
        title="Ограничение движения",
        type_id=event_type.id,
        status_id=None,
        lat=61.005,
        lng=69.002,
        web_user_id=2,
        created_at=datetime(2026, 11, 27, 9, 30, tzinfo=UTC),
    )
    session.add_all([first, second])
    await session.commit()
    return [first, second]


async def test_get_road_events_with_type_and_status(
    client: AsyncClient,
    events: list[RoadEvent],
) -> None:
    response = await client.post(EVENTS_ENDPOINT, json=build_command("getRoadEvents.php"))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert [item["title"] for item in body["data"]] == [
        "Ремонт перекрёстка",
        "Ограничение движения",
    ]
    first = body["data"][0]
    assert first["type"]["iconName"] == "works"
    assert first["status"]["isDefault"] is True
    assert first["status"]["isHidden"] is False
    assert "creationTimeUtc" in first
    assert body["data"][1]["status"] is None


async def test_get_road_event_types(client: AsyncClient, event_type: RoadEventType) -> None:
    response = await client.post(
        TYPES_ENDPOINT,
        json=build_command("getRoadEventTypes.php"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"] == [{"id": event_type.id, "name": "Дорожные работы", "iconName": "works"}]


@pytest.mark.parametrize(
    ("endpoint", "command"),
    [
        (EVENTS_ENDPOINT, "getRoadEvents.php"),
        (TYPES_ENDPOINT, "getRoadEventTypes.php"),
    ],
)
@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 26}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_road_event_reads_reject_invalid_credentials(
    client: AsyncClient,
    endpoint: str,
    command: str,
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(endpoint, json=build_command(command, **overrides))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == result
    assert body["reason"] == reason


async def test_rest_lists_road_events(client: AsyncClient, events: list[RoadEvent]) -> None:
    response = await client.get(REST_EVENTS_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert [item["title"] for item in body] == [
        "Ремонт перекрёстка",
        "Ограничение движения",
    ]
    assert body[0]["type"]["name"] == "Дорожные работы"


async def test_rest_lists_road_event_types(
    client: AsyncClient,
    event_type: RoadEventType,
) -> None:
    response = await client.get(REST_TYPES_ENDPOINT)

    assert response.status_code == 200
    assert response.json() == [
        {"id": event_type.id, "name": "Дорожные работы", "iconName": "works"}
    ]


async def test_rest_creates_road_event(
    client: AsyncClient,
    session: AsyncSession,
    event_type: RoadEventType,
) -> None:
    response = await client.post(
        REST_EVENTS_ENDPOINT,
        json={
            "title": "Новое событие",
            "typeId": event_type.id,
            "lat": 61.0,
            "lng": 69.0,
            "webUserId": 7,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Новое событие"
    assert body["lat"] == 61.0
    assert body["lng"] == 69.0
    assert body["type"]["id"] == event_type.id
    assert body["type"]["iconName"] == "works"
    assert body["status"] is None
    assert "creationTimeUtc" in body

    event = await session.get(RoadEvent, body["id"])
    assert event is not None
    assert event.web_user_id == 7


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(
            {"title": "", "typeId": 1, "lat": 61.0, "lng": 69.0, "webUserId": 1},
            id="empty-title",
        ),
        pytest.param(
            {"title": "Ок", "typeId": 1, "lat": 91.0, "lng": 69.0, "webUserId": 1},
            id="latitude-out-of-range",
        ),
        pytest.param(
            {"title": "Ок", "typeId": 1, "lat": 61.0, "lng": 69.0},
            id="missing-user",
        ),
    ],
)
async def test_rest_create_road_event_rejects_invalid_payload(
    client: AsyncClient,
    payload: dict[str, Any],
) -> None:
    response = await client.post(REST_EVENTS_ENDPOINT, json=payload)

    assert response.status_code == 422


async def test_openapi_documents_road_event_reads(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (EVENTS_ENDPOINT, TYPES_ENDPOINT):
        assert path in paths
        assert "post" in paths[path]
        assert paths[path]["post"]["tags"] == ["Protocol: Road events"]

    for path in (REST_EVENTS_ENDPOINT, REST_TYPES_ENDPOINT):
        assert path in paths

    assert paths[REST_EVENTS_ENDPOINT]["get"]["tags"] == ["REST API: Road events"]
    assert paths[REST_EVENTS_ENDPOINT]["post"]["tags"] == ["REST API: Road events"]
    assert paths[REST_EVENTS_ENDPOINT]["post"]["responses"]["201"]
    assert paths[REST_TYPES_ENDPOINT]["get"]["tags"] == ["REST API: Road events"]
