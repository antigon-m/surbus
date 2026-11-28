"""Тесты REST-эндпоинтов, не требующих учётных данных контроллера."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.address_point import AddressPoint
from app.db.models.system_window import SystemWindow

pytestmark = pytest.mark.anyio

WINDOWS_ENDPOINT = "/api/v1/system-windows"
ADDRESS_ENDPOINT = "/api/v1/addresses/nearest"


@pytest.fixture
async def windows(session: AsyncSession) -> list[SystemWindow]:
    """Добавить три системных окна."""

    items = [
        SystemWindow(name="Home", icon="home", url="/"),
        SystemWindow(name="Routes", icon="route", url="/routes"),
        SystemWindow(name="Analytics", icon=None, url="/analytics"),
    ]
    session.add_all(items)
    await session.commit()
    return items


@pytest.fixture
async def address_points(session: AsyncSession) -> list[AddressPoint]:
    """Добавить две адресные точки примерно в 120 метрах друг от друга."""

    items = [
        AddressPoint(
            lat=61.00417,
            lng=69.00194,
            house_number="1",
            road="улица Мира",
            city="Ханты-Мансийск",
            postcode="628011",
            country="Россия",
        ),
        AddressPoint(
            lat=61.00517,
            lng=69.00294,
            house_number="5",
            road="улица Чехова",
            city="Ханты-Мансийск",
            postcode="628012",
            country="Россия",
        ),
    ]
    session.add_all(items)
    await session.commit()
    return items


async def test_lists_windows_without_credentials(
    client: AsyncClient,
    windows: list[SystemWindow],
) -> None:
    response = await client.get(WINDOWS_ENDPOINT)

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert [item["name"] for item in payload["items"]] == ["Home", "Routes", "Analytics"]
    assert payload["items"][2]["icon"] is None


async def test_sorts_and_paginates_windows(
    client: AsyncClient,
    windows: list[SystemWindow],
) -> None:
    response = await client.get(
        WINDOWS_ENDPOINT,
        params={"sort": "name", "order": "desc", "skip": 1, "take": 1},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert [item["name"] for item in payload["items"]] == ["Home"]


async def test_filters_windows_by_name(client: AsyncClient, windows: list[SystemWindow]) -> None:
    response = await client.get(WINDOWS_ENDPOINT, params={"name": "O"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert {item["name"] for item in payload["items"]} == {"Home", "Routes"}


async def test_filters_windows_by_url(client: AsyncClient, windows: list[SystemWindow]) -> None:
    response = await client.get(WINDOWS_ENDPOINT, params={"url": "/routes"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["name"] == "Routes"


async def test_filters_windows_by_unknown_name(
    client: AsyncClient,
    windows: list[SystemWindow],
) -> None:
    response = await client.get(WINDOWS_ENDPOINT, params={"name": "Unknown"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 0
    assert payload["items"] == []


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"take": 1001}, id="take-too-large"),
        pytest.param({"skip": -1}, id="negative-skip"),
        pytest.param({"sort": "unknown"}, id="unknown-sort-field"),
        pytest.param({"order": "sideways"}, id="unknown-order"),
    ],
)
async def test_rejects_invalid_windows_query(
    client: AsyncClient,
    windows: list[SystemWindow],
    params: dict[str, str | int],
) -> None:
    response = await client.get(WINDOWS_ENDPOINT, params=params)

    assert response.status_code == 422


async def test_returns_nearest_address(
    client: AsyncClient,
    address_points: list[AddressPoint],
) -> None:
    response = await client.get(
        ADDRESS_ENDPOINT,
        params={"lat": 61.00418, "lng": 69.00195},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["houseNumber"] == "1"
    assert payload["road"] == "улица Мира"
    assert payload["city"] == "Ханты-Мансийск"


async def test_returns_404_outside_search_radius(
    client: AsyncClient,
    address_points: list[AddressPoint],
) -> None:
    response = await client.get(
        ADDRESS_ENDPOINT,
        params={"lat": 55.7558, "lng": 37.6173},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Адрес в радиусе поиска не найден."


@pytest.mark.parametrize(
    ("lat", "lng"),
    [
        pytest.param(90.1, 69.0, id="latitude-out-of-range"),
        pytest.param(61.0, 180.1, id="longitude-out-of-range"),
    ],
)
async def test_rejects_invalid_coordinates(
    client: AsyncClient,
    address_points: list[AddressPoint],
    lat: float,
    lng: float,
) -> None:
    response = await client.get(
        ADDRESS_ENDPOINT,
        params={"lat": lat, "lng": lng},
    )

    assert response.status_code == 422
