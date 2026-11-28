"""Тесты команд авторизации ``login`` и ``logout``."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.auth import WebUser, WebUserSession
from app.utils.security import hash_password
from tests.builders import AUTHORIZATION_CONTROLLER_ID, build_command

pytestmark = pytest.mark.anyio

LOGIN_ENDPOINT = "/login"
LOGOUT_ENDPOINT = "/logout"
REST_LOGIN_ENDPOINT = "/api/v1/auth/login"
REST_LOGOUT_ENDPOINT = "/api/v1/auth/logout"


@pytest.fixture
async def user(session: AsyncSession) -> WebUser:
    """Добавить пользователя с паролем ``secret``."""

    item = WebUser(
        login="demo",
        password_hash=hash_password("secret"),
        description="Демонстрационный пользователь",
    )
    session.add(item)
    await session.commit()
    return item


def build_login(
    data: dict[str, Any] | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    """Построить тело команды ``login`` контроллера авторизации."""

    payload = data if data is not None else {"user": "demo", "pass": "secret"}
    values: dict[str, Any] = {"ct": AUTHORIZATION_CONTROLLER_ID}
    values.update(overrides)
    return build_command("login", payload, **values)


def build_logout(token: str, **overrides: Any) -> dict[str, Any]:
    """Построить тело команды ``logout`` контроллера авторизации."""

    values: dict[str, Any] = {"ct": AUTHORIZATION_CONTROLLER_ID}
    values.update(overrides)
    return build_command("logout", t=token, **values)


async def test_login_returns_token(client: AsyncClient, user: WebUser) -> None:
    response = await client.post(LOGIN_ENDPOINT, json=build_login())

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"]["token"]
    assert body["data"]["userId"] == str(user.id)
    assert body["data"]["userDescription"] == "Демонстрационный пользователь"


async def test_login_creates_session(
    client: AsyncClient,
    user: WebUser,
    session: AsyncSession,
) -> None:
    response = await client.post(LOGIN_ENDPOINT, json=build_login())
    token = response.json()["data"]["token"]

    stored = await session.scalar(select(WebUserSession).where(WebUserSession.token == token))
    assert stored is not None
    assert stored.user_id == user.id


async def test_login_rejects_wrong_password(client: AsyncClient, user: WebUser) -> None:
    response = await client.post(
        LOGIN_ENDPOINT,
        json=build_login({"user": "demo", "pass": "wrong"}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "fail"
    assert body["reason"] == "invalid_credentials"
    assert body["message"] == "Неверный логин или пароль."
    assert body["data"] is None


async def test_login_rejects_unknown_user(client: AsyncClient, user: WebUser) -> None:
    response = await client.post(
        LOGIN_ENDPOINT,
        json=build_login({"user": "unknown", "pass": "secret"}),
    )

    assert response.status_code == 200
    assert response.json()["r"] == "fail"
    assert response.json()["reason"] == "invalid_credentials"


async def test_login_rejects_unknown_controller(client: AsyncClient, user: WebUser) -> None:
    response = await client.post(LOGIN_ENDPOINT, json=build_login(ct=23))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "denied"
    assert body["reason"] == "unknown_controller"


async def test_login_requires_password(client: AsyncClient, user: WebUser) -> None:
    response = await client.post(LOGIN_ENDPOINT, json=build_login({"user": "demo"}))

    assert response.status_code == 422


async def test_login_available_under_versioned_prefix(
    client: AsyncClient,
    user: WebUser,
) -> None:
    response = await client.post("/api/v1/login", json=build_login())

    assert response.status_code == 200
    assert response.json()["r"] == "ok"


async def test_logout_deletes_session(
    client: AsyncClient,
    user: WebUser,
    session: AsyncSession,
) -> None:
    login = await client.post(LOGIN_ENDPOINT, json=build_login())
    token = login.json()["data"]["token"]

    response = await client.post(LOGOUT_ENDPOINT, json=build_logout(token))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"] is None
    stored = await session.scalar(select(WebUserSession).where(WebUserSession.token == token))
    assert stored is None


async def test_logout_is_idempotent(client: AsyncClient, user: WebUser) -> None:
    first = await client.post(LOGOUT_ENDPOINT, json=build_logout("unknown-token"))
    second = await client.post(LOGOUT_ENDPOINT, json=build_logout("unknown-token"))

    assert first.json()["r"] == "ok"
    assert second.json()["r"] == "ok"


async def test_logout_rejects_unknown_controller(client: AsyncClient) -> None:
    response = await client.post(LOGOUT_ENDPOINT, json=build_logout("token", ct=23))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "denied"
    assert body["reason"] == "unknown_controller"


async def test_logout_available_under_versioned_prefix(
    client: AsyncClient,
    user: WebUser,
) -> None:
    response = await client.post("/api/v1/logout", json=build_logout("token"))

    assert response.status_code == 200
    assert response.json()["r"] == "ok"


async def test_openapi_documents_authorization(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in ("/login", "/logout", "/api/v1/login", "/api/v1/logout"):
        assert path in paths
        assert "post" in paths[path]

    assert paths["/login"]["post"]["tags"] == ["Protocol: Authorization"]
    assert paths["/login"]["post"]["summary"] == "Авторизоваться"
    assert paths["/logout"]["post"]["summary"] == "Деавторизоваться"

    assert REST_LOGIN_ENDPOINT in paths
    assert "post" in paths[REST_LOGIN_ENDPOINT]
    assert paths[REST_LOGIN_ENDPOINT]["post"]["tags"] == ["REST API: Authorization"]
    assert paths[REST_LOGIN_ENDPOINT]["post"]["summary"] == "Авторизоваться (REST)"
    assert REST_LOGOUT_ENDPOINT in paths
    assert "post" in paths[REST_LOGOUT_ENDPOINT]
    assert paths[REST_LOGOUT_ENDPOINT]["post"]["tags"] == ["REST API: Authorization"]


async def test_rest_login_returns_token(client: AsyncClient, user: WebUser) -> None:
    response = await client.post(
        REST_LOGIN_ENDPOINT,
        json={"user": "demo", "pass": "secret"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token"]
    assert body["userId"] == str(user.id)
    assert body["userDescription"] == "Демонстрационный пользователь"


async def test_rest_login_rejects_wrong_password(
    client: AsyncClient,
    user: WebUser,
) -> None:
    response = await client.post(
        REST_LOGIN_ENDPOINT,
        json={"user": "demo", "pass": "wrong"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Неверный логин или пароль."


async def test_rest_logout_deletes_session(
    client: AsyncClient,
    user: WebUser,
    session: AsyncSession,
) -> None:
    login = await client.post(
        REST_LOGIN_ENDPOINT,
        json={"user": "demo", "pass": "secret"},
    )
    token = login.json()["token"]

    response = await client.post(REST_LOGOUT_ENDPOINT, json={"token": token})

    assert response.status_code == 204
    assert response.content == b""
    stored = await session.scalar(select(WebUserSession).where(WebUserSession.token == token))
    assert stored is None


async def test_rest_logout_is_idempotent(client: AsyncClient) -> None:
    response = await client.post(REST_LOGOUT_ENDPOINT, json={"token": "unknown-token"})

    assert response.status_code == 204
