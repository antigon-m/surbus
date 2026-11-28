"""Тесты справочных данных транспортного портала.

Покрывают команды ``getRegions.php``, ``getStations.php``, ``getTags.php`` и их
REST-аналоги ``/api/v1/regions``, ``/api/v1/stations``, ``/api/v1/tags``.
"""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.region import Region
from app.db.models.station import Station
from app.db.models.tag import Tag
from tests.builders import build_transport_command

pytestmark = pytest.mark.anyio

REGIONS_ENDPOINT = "/getRegions.php"
STATIONS_ENDPOINT = "/getStations.php"
TAGS_ENDPOINT = "/getTags.php"

REST_REGIONS_ENDPOINT = "/api/v1/regions"
REST_STATIONS_ENDPOINT = "/api/v1/stations"
REST_TAGS_ENDPOINT = "/api/v1/tags"


@pytest.fixture
async def regions(session: AsyncSession) -> list[Region]:
    """Добавить два региона."""

    items = [
        Region(name="Ханты-Мансийский автономный округ", lat=61.0, lng=69.0, zoom=10),
        Region(name="Свердловская область", lat=56.8, lng=60.6, zoom=8),
    ]
    session.add_all(items)
    await session.commit()
    return items


@pytest.fixture
async def tags(session: AsyncSession) -> list[Tag]:
    """Добавить тэги новостей и остановок."""

    items = [
        Tag(name="Транспорт", symbols="bus", for_entity_type_id=63),
        Tag(name="Ремонт", symbols="tools", for_entity_type_id=63),
        Tag(name="Остановка", symbols="stop", for_entity_type_id=12),
    ]
    session.add_all(items)
    await session.commit()
    return items


@pytest.fixture
async def stations(session: AsyncSession, tags: list[Tag]) -> list[Station]:
    """Добавить две остановки; у первой есть тэг."""

    items = [
        Station(
            name="Автовокзал",
            description="Городской автовокзал",
            address="улица Мира, 1",
            direction=90,
            lat=61.00417,
            lng=69.00194,
            short_name="Вокзал",
            tags=[{"id": tags[0].id, "name": tags[0].name, "symbols": tags[0].symbols}],
        ),
        Station(
            name="Улица Чехова",
            description=None,
            address="улица Чехова, 5",
            direction=180,
            lat=61.005,
            lng=69.002,
            short_name=None,
            tags=[],
        ),
    ]
    session.add_all(items)
    await session.commit()
    return items


async def test_get_regions(client: AsyncClient, regions: list[Region]) -> None:
    response = await client.post(REGIONS_ENDPOINT, json=build_transport_command("getRegions.php"))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert [item["name"] for item in body["data"]] == [item.name for item in regions]
    assert body["data"][0]["zoom"] == 10


async def test_get_stations_with_search(
    client: AsyncClient,
    stations: list[Station],
) -> None:
    response = await client.post(
        STATIONS_ENDPOINT,
        json=build_transport_command("getStations.php", {"q": "Вокзал"}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert [item["name"] for item in body["data"]] == ["Автовокзал"]
    first = body["data"][0]
    assert first["adress"] == "улица Мира, 1"
    assert first["shortname"] == "Вокзал"
    assert first["tags"][0]["name"] == "Транспорт"


async def test_get_stations_paginates(
    client: AsyncClient,
    stations: list[Station],
) -> None:
    response = await client.post(
        STATIONS_ENDPOINT,
        json=build_transport_command("getStations.php", {"skip": 1, "take": 1}),
    )

    assert [item["name"] for item in response.json()["data"]] == ["Улица Чехова"]


async def test_get_tags_filters_by_entity_type(
    client: AsyncClient,
    tags: list[Tag],
) -> None:
    response = await client.post(
        TAGS_ENDPOINT,
        json=build_transport_command("getTags.php", {"forEntityTypeId": 63}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert [item["name"] for item in body["data"]] == ["Транспорт", "Ремонт"]


@pytest.mark.parametrize(
    ("endpoint", "command"),
    [
        (REGIONS_ENDPOINT, "getRegions.php"),
        (STATIONS_ENDPOINT, "getStations.php"),
        (TAGS_ENDPOINT, "getTags.php"),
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
async def test_reference_commands_reject_invalid_credentials(
    client: AsyncClient,
    endpoint: str,
    command: str,
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        endpoint,
        json=build_transport_command(command, **overrides),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == result
    assert body["reason"] == reason


async def test_rest_lists_regions(client: AsyncClient, regions: list[Region]) -> None:
    response = await client.get(REST_REGIONS_ENDPOINT)

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == [item.name for item in regions]


async def test_rest_lists_stations(
    client: AsyncClient,
    stations: list[Station],
) -> None:
    response = await client.get(REST_STATIONS_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert [item["name"] for item in body] == ["Автовокзал", "Улица Чехова"]
    assert body[0]["adress"] == "улица Мира, 1"


async def test_rest_stations_supports_search_and_pagination(
    client: AsyncClient,
    stations: list[Station],
) -> None:
    response = await client.get(
        REST_STATIONS_ENDPOINT,
        params={"q": "Чехова", "skip": 0, "take": 10},
    )

    assert [item["name"] for item in response.json()] == ["Улица Чехова"]


async def test_rest_lists_tags_with_filter(client: AsyncClient, tags: list[Tag]) -> None:
    response = await client.get(REST_TAGS_ENDPOINT, params={"forEntityTypeId": 12})

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Остановка"]


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"take": 1001}, id="take-too-large"),
        pytest.param({"skip": -1}, id="negative-skip"),
    ],
)
async def test_rest_stations_reject_invalid_query(
    client: AsyncClient,
    stations: list[Station],
    params: dict[str, int],
) -> None:
    response = await client.get(REST_STATIONS_ENDPOINT, params=params)

    assert response.status_code == 422


async def test_openapi_documents_reference_data(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (
        REGIONS_ENDPOINT,
        STATIONS_ENDPOINT,
        TAGS_ENDPOINT,
        f"/api/v1{REGIONS_ENDPOINT}",
    ):
        assert path in paths
        assert "post" in paths[path]

    assert paths[REGIONS_ENDPOINT]["post"]["tags"] == ["Protocol: Reference data"]
    assert paths[REGIONS_ENDPOINT]["post"]["summary"] == "Получить список регионов"

    for path in (REST_REGIONS_ENDPOINT, REST_STATIONS_ENDPOINT, REST_TAGS_ENDPOINT):
        assert path in paths
        assert "get" in paths[path]
        assert paths[path]["get"]["tags"] == ["REST API: Reference data"]
