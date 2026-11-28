"""Тесты команд новостей портала.

Покрывают команды ``getNews.php``, ``getNewsById.php`` и REST-ресурсы
``/api/v1/news``, ``/api/v1/news/{id}``.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.news import News
from app.db.models.tag import Tag
from tests.builders import build_transport_command

pytestmark = pytest.mark.anyio

LIST_ENDPOINT = "/getNews.php"
BY_ID_ENDPOINT = "/getNewsById.php"

REST_LIST_ENDPOINT = "/api/v1/news"
REST_ITEM_ENDPOINT = "/api/v1/news/{news_id}"


@pytest.fixture
async def news_tag(session: AsyncSession) -> Tag:
    """Добавить тэг новостей."""

    item = Tag(name="Транспорт", symbols="bus", for_entity_type_id=63)
    session.add(item)
    await session.commit()
    return item


@pytest.fixture
async def news_items(session: AsyncSession, news_tag: Tag) -> list[News]:
    """Добавить две новости; у первой есть тэг."""

    first = News(
        title="Уборка улиц",
        content_html="<p>Работы на улице Мира</p>",
        start_show_time_utc=datetime(2026, 11, 28, 10, 0, tzinfo=UTC),
    )
    first.tags.append(news_tag)
    second = News(
        title="Изменение маршрута",
        content_html="<p>Маршрут 5 едет в объезд</p>",
        start_show_time_utc=datetime(2026, 11, 27, 9, 30, tzinfo=UTC),
    )
    session.add_all([first, second])
    await session.commit()
    return [first, second]


async def test_get_news_ordered_by_date(
    client: AsyncClient,
    news_items: list[News],
) -> None:
    response = await client.post(LIST_ENDPOINT, json=build_transport_command("getNews.php"))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert [item["title"] for item in body["data"]] == ["Уборка улиц", "Изменение маршрута"]
    first = body["data"][0]
    assert first["contentHtml"] == "<p>Работы на улице Мира</p>"
    assert first["tags"][0]["name"] == "Транспорт"
    assert "startShowTimeUtc" in first


async def test_get_news_searches_by_query(
    client: AsyncClient,
    news_items: list[News],
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_transport_command("getNews.php", {"q": "объезд"}),
    )

    assert [item["title"] for item in response.json()["data"]] == ["Изменение маршрута"]


async def test_get_news_filters_by_date(
    client: AsyncClient,
    news_items: list[News],
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_transport_command("getNews.php", {"date": "2026-11-27"}),
    )

    assert [item["title"] for item in response.json()["data"]] == ["Изменение маршрута"]


async def test_get_news_by_id(client: AsyncClient, news_items: list[News]) -> None:
    response = await client.post(
        BY_ID_ENDPOINT,
        json=build_transport_command("getNewsById.php", {"nid": news_items[0].id}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"]["id"] == news_items[0].id
    assert body["data"]["title"] == "Уборка улиц"


async def test_get_news_by_unknown_id_returns_empty(
    client: AsyncClient,
    news_items: list[News],
) -> None:
    response = await client.post(
        BY_ID_ENDPOINT,
        json=build_transport_command("getNewsById.php", {"nid": 9999}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"] is None


@pytest.mark.parametrize(
    ("endpoint", "command", "data"),
    [
        (LIST_ENDPOINT, "getNews.php", {}),
        (BY_ID_ENDPOINT, "getNewsById.php", {"nid": 1}),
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
async def test_news_commands_reject_invalid_credentials(
    client: AsyncClient,
    endpoint: str,
    command: str,
    data: dict[str, Any],
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        endpoint,
        json=build_transport_command(command, data, **overrides),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == result
    assert body["reason"] == reason


async def test_rest_lists_news(client: AsyncClient, news_items: list[News]) -> None:
    response = await client.get(REST_LIST_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert [item["title"] for item in body] == ["Уборка улиц", "Изменение маршрута"]
    assert body[0]["tags"][0]["name"] == "Транспорт"


async def test_rest_news_supports_query(client: AsyncClient, news_items: list[News]) -> None:
    response = await client.get(REST_LIST_ENDPOINT, params={"q": "Уборка"})

    assert [item["title"] for item in response.json()] == ["Уборка улиц"]


async def test_rest_news_item(client: AsyncClient, news_items: list[News]) -> None:
    response = await client.get(REST_ITEM_ENDPOINT.format(news_id=news_items[1].id))

    assert response.status_code == 200
    assert response.json()["title"] == "Изменение маршрута"


async def test_rest_news_item_returns_404(
    client: AsyncClient,
    news_items: list[News],
) -> None:
    response = await client.get(REST_ITEM_ENDPOINT.format(news_id=9999))

    assert response.status_code == 404
    assert response.json()["detail"] == "Новость не найдена."


async def test_openapi_documents_news(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (LIST_ENDPOINT, BY_ID_ENDPOINT, f"/api/v1{LIST_ENDPOINT}"):
        assert path in paths
        assert "post" in paths[path]

    assert paths[LIST_ENDPOINT]["post"]["tags"] == ["Protocol: News"]
    assert paths[LIST_ENDPOINT]["post"]["summary"] == "Получить список новостей"

    assert REST_LIST_ENDPOINT in paths
    assert paths[REST_LIST_ENDPOINT]["get"]["tags"] == ["REST API: News"]
    assert "/api/v1/news/{news_id}" in paths
    assert paths["/api/v1/news/{news_id}"]["get"]["tags"] == ["REST API: News"]
