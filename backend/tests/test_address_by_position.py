"""Тесты эндпоинта ``getAddressByPosition``."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.address_point import AddressPoint
from tests.builders import build_command

pytestmark = pytest.mark.anyio

ENDPOINT = "/getAddressByPosition"

FIRST_POINT = {
    "lat": 61.00417,
    "lng": 69.00194,
    "house_number": "1",
    "road": "улица Мира",
    "city": "Ханты-Мансийск",
    "state": "Ханты-Мансийский автономный округ — Югра",
    "region": "Ханты-Мансийский автономный округ — Югра",
    "postcode": "628011",
    "country": "Россия",
}

SECOND_POINT = {
    "lat": 61.00517,
    "lng": 69.00294,
    "house_number": "5",
    "road": "улица Чехова",
    "city": "Ханты-Мансийск",
    "state": "Ханты-Мансийский автономный округ — Югра",
    "region": "Ханты-Мансийский автономный округ — Югра",
    "postcode": "628012",
    "country": "Россия",
}


@pytest.fixture
async def address_points(session: AsyncSession) -> list[AddressPoint]:
    """Seed two address points about 120 meters apart."""

    items = [AddressPoint(**FIRST_POINT), AddressPoint(**SECOND_POINT)]
    session.add_all(items)
    await session.commit()
    return items


async def test_returns_nearest_address(
    client: AsyncClient,
    address_points: list[AddressPoint],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "getAddressByPosition",
            {"lat": 61.00418, "lng": 69.00195},
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert "r" not in payload
    assert payload["houseNumber"] == "1"
    assert payload["road"] == "улица Мира"
    assert payload["city"] == "Ханты-Мансийск"
    assert payload["postcode"] == "628011"
    assert payload["country"] == "Россия"


async def test_selects_the_closest_point(
    client: AsyncClient,
    address_points: list[AddressPoint],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "getAddressByPosition",
            {"lat": 61.00516, "lng": 69.00295},
        ),
    )

    payload = response.json()
    assert payload["houseNumber"] == "5"
    assert payload["road"] == "улица Чехова"


async def test_returns_empty_address_outside_radius(
    client: AsyncClient,
    address_points: list[AddressPoint],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "getAddressByPosition",
            {"lat": 55.7558, "lng": 37.6173},
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert "r" not in payload
    assert payload["city"] is None
    assert payload["road"] is None
    assert set(payload) == {
        "houseNumber",
        "road",
        "cityDistrict",
        "city",
        "village",
        "state",
        "region",
        "postcode",
        "country",
    }


async def test_versioned_path_is_available(
    client: AsyncClient,
    address_points: list[AddressPoint],
) -> None:
    response = await client.post(
        "/api/v1/getAddressByPosition",
        json=build_command(
            "getAddressByPosition",
            {"lat": 61.00418, "lng": 69.00195},
        ),
    )

    assert response.status_code == 200
    assert response.json()["road"] == "улица Мира"


@pytest.mark.parametrize(
    ("coordinates", "field"),
    [
        ({"lat": 90.1, "lng": 69.0}, "lat"),
        ({"lat": 61.0, "lng": 180.1}, "lng"),
        ({"lat": 61.0}, "lng"),
    ],
)
async def test_rejects_invalid_coordinates(
    client: AsyncClient,
    address_points: list[AddressPoint],
    coordinates: dict[str, float],
    field: str,
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command("getAddressByPosition", coordinates),
    )

    assert response.status_code == 422
    details = response.json()["detail"]
    assert any(field in item["loc"] for item in details)


@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 99}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_rejects_invalid_credentials(
    client: AsyncClient,
    address_points: list[AddressPoint],
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "getAddressByPosition",
            {"lat": 61.00417, "lng": 69.00194},
            **overrides,
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["message"]
    assert "houseNumber" not in payload


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            build_command("unknownCommand", {"lat": 61.0, "lng": 69.0}),
            id="unknown-command",
        ),
        pytest.param(
            build_command("getAddressByPosition"),
            id="missing-data",
        ),
        pytest.param(
            {
                "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                "ct": 23,
                "cd": "getAddressByPosition",
                "reg": 86002,
            },
            id="missing-data-field",
        ),
    ],
)
async def test_rejects_invalid_payload(
    client: AsyncClient,
    address_points: list[AddressPoint],
    body: dict[str, Any],
) -> None:
    response = await client.post(ENDPOINT, json=body)

    assert response.status_code == 422
