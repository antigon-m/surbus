"""Тесты эндпоинта ``loadSystemWindows``."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.system_window import SystemWindow
from tests.builders import build_command

pytestmark = pytest.mark.anyio

ENDPOINT = "/loadSystemWindows"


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


async def test_returns_all_windows(
    client: AsyncClient,
    windows: list[SystemWindow],
) -> None:
    response = await client.post(ENDPOINT, json=build_command("loadSystemWindows", {}))

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert payload["reason"] is None
    assert payload["message"] is None
    assert payload["data"]["totalCount"] is None
    assert [item["name"] for item in payload["data"]["entities"]] == [
        "Home",
        "Routes",
        "Analytics",
    ]
    assert payload["data"]["entities"][2]["icon"] is None


async def test_versioned_path_is_available(
    client: AsyncClient,
    windows: list[SystemWindow],
) -> None:
    response = await client.post(
        "/api/v1/loadSystemWindows",
        json=build_command("loadSystemWindows", {}),
    )

    assert response.status_code == 200
    assert response.json()["r"] == "ok"
    assert len(response.json()["data"]["entities"]) == 3


async def test_returns_total_count_when_requested(
    client: AsyncClient,
    windows: list[SystemWindow],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "loadSystemWindows",
            {
                "sort": [{"field": "name", "direction": "asc"}],
                "skip": 1,
                "take": 1,
                "requireTotalCount": True,
            },
        ),
    )

    data = response.json()["data"]
    assert data["totalCount"] == 3
    assert [item["name"] for item in data["entities"]] == ["Home"]


async def test_sorts_descending(client: AsyncClient, windows: list[SystemWindow]) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "loadSystemWindows",
            {"sort": [{"field": "name", "direction": "desc"}], "take": 2},
        ),
    )

    names = [item["name"] for item in response.json()["data"]["entities"]]
    assert names == ["Routes", "Home"]


async def test_paginates(client: AsyncClient, windows: list[SystemWindow]) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command("loadSystemWindows", {"skip": 1, "take": 1}),
    )

    entities = response.json()["data"]["entities"]
    assert len(entities) == 1
    assert entities[0]["name"] == "Routes"


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ({"field": "name", "operator": "contains", "value": "o"}, {"Home", "Routes"}),
        ({"field": "name", "operator": "startswith", "value": "r"}, {"Routes"}),
        ({"field": "name", "operator": "endswith", "value": "s"}, {"Routes", "Analytics"}),
        ({"field": "url", "operator": "eq", "value": "/"}, {"Home"}),
        ({"field": "id", "operator": "gt", "value": 1}, {"Routes", "Analytics"}),
        ({"field": "id", "operator": "in", "value": [1, 3]}, {"Home", "Analytics"}),
    ],
)
async def test_filters(
    client: AsyncClient,
    windows: list[SystemWindow],
    condition: dict[str, Any],
    expected: set[str],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "loadSystemWindows",
            {"filter": [condition], "requireTotalCount": True},
        ),
    )

    payload = response.json()
    assert payload["r"] == "ok"
    assert {item["name"] for item in payload["data"]["entities"]} == expected
    assert payload["data"]["totalCount"] == len(expected)


async def test_filter_returns_empty_page(
    client: AsyncClient,
    windows: list[SystemWindow],
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command(
            "loadSystemWindows",
            {
                "filter": [{"field": "name", "operator": "eq", "value": "Unknown"}],
                "requireTotalCount": True,
            },
        ),
    )

    data = response.json()["data"]
    assert data["entities"] == []
    assert data["totalCount"] == 0


@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"t": "неверный-токен"}, "no auth", "invalid_token"),
        ({"ct": 99}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_rejects_invalid_credentials(
    client: AsyncClient,
    windows: list[SystemWindow],
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        ENDPOINT,
        json=build_command("loadSystemWindows", {}, **overrides),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["data"] is None


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            {"ct": 23, "cd": "loadSystemWindows", "reg": 86002},
            id="missing-token",
        ),
        pytest.param(
            build_command("unknownCommand", {}),
            id="unknown-command",
        ),
        pytest.param(
            build_command("loadSystemWindows", {"take": 1001}),
            id="take-too-large",
        ),
        pytest.param(
            build_command(
                "loadSystemWindows",
                {"filter": [{"field": "unknown", "value": "x"}]},
            ),
            id="unknown-filter-field",
        ),
        pytest.param(
            build_command(
                "loadSystemWindows",
                {"filter": [{"field": "name", "operator": "in", "value": "x"}]},
            ),
            id="in-with-scalar",
        ),
        pytest.param(
            build_command(
                "loadSystemWindows",
                {"filter": [{"field": "id", "operator": "contains", "value": "1"}]},
            ),
            id="contains-on-numeric-field",
        ),
    ],
)
async def test_rejects_invalid_payload(
    client: AsyncClient,
    windows: list[SystemWindow],
    body: dict[str, Any],
) -> None:
    response = await client.post(ENDPOINT, json=body)

    assert response.status_code == 422
