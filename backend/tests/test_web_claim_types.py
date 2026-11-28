"""Тесты справочника типов обращений.

Покрывают команду ``getWebClaimTypes.php`` и REST-аналог
``/api/v1/web-claim-types``.
"""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.web_claim import WebClaimType
from tests.builders import build_command

pytestmark = pytest.mark.anyio

TYPES_ENDPOINT = "/getWebClaimTypes.php"
REST_TYPES_ENDPOINT = "/api/v1/web-claim-types"


@pytest.fixture
async def claim_types(session: AsyncSession) -> list[WebClaimType]:
    """Добавить два типа обращений."""

    items = [WebClaimType(name="ДТП"), WebClaimType(name="Ремонт дороги")]
    session.add_all(items)
    await session.commit()
    return items


async def test_get_web_claim_types(
    client: AsyncClient,
    claim_types: list[WebClaimType],
) -> None:
    response = await client.post(
        TYPES_ENDPOINT,
        json=build_command("getWebClaimTypes.php"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert [item["name"] for item in body["data"]] == ["ДТП", "Ремонт дороги"]


@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 26}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_get_web_claim_types_rejects_invalid_credentials(
    client: AsyncClient,
    claim_types: list[WebClaimType],
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        TYPES_ENDPOINT,
        json=build_command("getWebClaimTypes.php", **overrides),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == result
    assert body["reason"] == reason


async def test_rest_lists_web_claim_types(
    client: AsyncClient,
    claim_types: list[WebClaimType],
) -> None:
    response = await client.get(REST_TYPES_ENDPOINT)

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["ДТП", "Ремонт дороги"]


async def test_openapi_documents_web_claim_types(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    assert TYPES_ENDPOINT in paths
    assert paths[TYPES_ENDPOINT]["post"]["tags"] == ["Protocol: Web claims"]
    assert paths[TYPES_ENDPOINT]["post"]["summary"] == "Получить типы обращений"

    assert REST_TYPES_ENDPOINT in paths
    assert paths[REST_TYPES_ENDPOINT]["get"]["tags"] == ["REST API: Web claims"]
