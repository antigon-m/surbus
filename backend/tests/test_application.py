"""Тесты health-check и сгенерированной документации OpenAPI."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.anyio


async def test_health_check(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_openapi_documents_both_command_paths(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (
        "/loadSystemWindows",
        "/getAddressByPosition",
        "/api/v1/loadSystemWindows",
        "/api/v1/getAddressByPosition",
    ):
        assert path in paths
        assert "post" in paths[path]

    assert paths["/loadSystemWindows"]["post"]["summary"] == "Получить список окон"
    assert paths["/getAddressByPosition"]["post"]["summary"] == "Получить адрес по координатам"

    for path in (
        "/api/v1/system-windows",
        "/api/v1/addresses/nearest",
    ):
        assert path in paths
        assert "get" in paths[path]

    assert paths["/api/v1/system-windows"]["get"]["summary"] == "Получить список окон (REST)"
    assert (
        paths["/api/v1/addresses/nearest"]["get"]["summary"]
        == "Получить адрес по координатам (REST)"
    )

    operation_ids = [
        operation["operationId"] for path in paths.values() for operation in path.values()
    ]
    assert len(operation_ids) == len(set(operation_ids))
