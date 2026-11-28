"""Тесты команды ``precaptchaRequest.php`` и её REST-варианта."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.anyio

ENDPOINT = "/precaptchaRequest.php"
REST_ENDPOINT = "/api/v1/auth/precaptcha"


async def test_precaptcha_returns_success(client: AsyncClient) -> None:
    response = await client.post(
        ENDPOINT,
        json={"cd": "precaptchaRequest.php", "tk": ""},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["reason"] == "precaptcha success"
    assert body["data"] == {"precaptcha": True}


async def test_precaptcha_without_token(client: AsyncClient) -> None:
    response = await client.post(ENDPOINT, json={"cd": "precaptchaRequest.php"})

    assert response.status_code == 200
    assert response.json()["data"] == {"precaptcha": True}


async def test_rest_precaptcha(client: AsyncClient) -> None:
    response = await client.post(REST_ENDPOINT)

    assert response.status_code == 200
    assert response.json() == {"precaptcha": True}


async def test_openapi_documents_precaptcha(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (ENDPOINT, f"/api/v1{ENDPOINT}"):
        assert path in paths
        assert "post" in paths[path]

    assert paths[ENDPOINT]["post"]["tags"] == ["Protocol: Authorization"]
    assert REST_ENDPOINT in paths
    assert paths[REST_ENDPOINT]["post"]["tags"] == ["REST API: Authorization"]
