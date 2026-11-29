"""Тесты команд маршрутов транспортного портала."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.route import Route, RoutePoint, RouteStation, RouteSubroute, StationRoute
from tests.builders import build_transport_command

pytestmark = pytest.mark.anyio

ROUTES_ENDPOINT = "/getRoutes.php"
STATION_ROUTES_ENDPOINT = "/getStationRoutes.php"
ROUTE_BY_ID_ENDPOINT = "/getRouteById.php"


@pytest.fixture
async def routes(session: AsyncSession) -> list[Route]:
    """Добавить три маршрута, подмаршрут, остановки и связи с остановками."""

    route_a = Route(
        name="Маршрут 1",
        number="1",
        route_type_id=1,
        short_name="1",
        from_station="Вокзал",
        to_station="Центр",
        type="Автобус",
        route_regular_type_id=1,
        is_active=1,
        length=12.5,
        duration=45.0,
        note="Примечание",
        company_name="Перевозчик А",
        price=30.0,
        tags={"color": "red"},
    )
    route_a.subroutes.append(
        RouteSubroute(
            name="Прямой",
            points=[
                RoutePoint(lat=61.0, lng=69.0),
                RoutePoint(lat=61.1, lng=69.1),
            ],
            stations=[
                RouteStation(
                    name="Вокзал",
                    description="Начало",
                    lat=61.0,
                    lng=69.0,
                    direction=90,
                )
            ],
        )
    )
    route_b = Route(
        name="Маршрут 2",
        number="2",
        route_type_id=2,
        short_name="2",
        from_station="Центр",
        to_station="Аэропорт",
        type="Троллейбус",
        route_regular_type_id=2,
        is_active=1,
        length=20.0,
        duration=60.0,
        note=None,
        company_name="Перевозчик Б",
        price=40.0,
        tags={},
    )
    route_c = Route(
        name="Экспресс",
        number="10",
        route_type_id=1,
        short_name="10",
        from_station="Аэропорт",
        to_station="Вокзал",
        type="Автобус",
        route_regular_type_id=1,
        is_active=0,
        length=30.0,
        duration=70.0,
        note=None,
        company_name="Перевозчик В",
        price=50.0,
        tags={},
    )
    session.add_all([route_a, route_b, route_c])
    await session.commit()

    session.add_all(
        [
            StationRoute(station_id=10, route_id=route_a.id),
            StationRoute(station_id=10, route_id=route_b.id),
            StationRoute(station_id=20, route_id=route_c.id),
        ]
    )
    await session.commit()
    return [route_a, route_b, route_c]


async def test_lists_all_routes(client: AsyncClient, routes: list[Route]) -> None:
    response = await client.post(
        ROUTES_ENDPOINT,
        json=build_transport_command("getRoutes.php", {}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["name"] for item in payload["data"]] == [
        "Маршрут 1",
        "Маршрут 2",
        "Экспресс",
    ]
    assert payload["data"][0] == {
        "id": routes[0].id,
        "name": "Маршрут 1",
        "number": "1",
        "routeTypeId": 1,
        "shortName": "1",
        "fromStation": "Вокзал",
        "toStation": "Центр",
        "tags": {"color": "red"},
        "companyName": "Перевозчик А",
        "price": 30.0,
    }


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        pytest.param("Центр", ["Маршрут 1", "Маршрут 2"], id="matches-stations"),
        pytest.param("кспресс", ["Экспресс"], id="matches-name-substring"),
        pytest.param("2", ["Маршрут 2"], id="matches-number-and-name"),
    ],
)
async def test_search_matches_any_field(
    client: AsyncClient,
    routes: list[Route],
    query: str,
    expected: list[str],
) -> None:
    response = await client.post(
        ROUTES_ENDPOINT,
        json=build_transport_command("getRoutes.php", {"q": query}),
    )

    payload = response.json()
    assert [item["name"] for item in payload["data"]] == expected


async def test_sorts_and_paginates(client: AsyncClient, routes: list[Route]) -> None:
    response = await client.post(
        ROUTES_ENDPOINT,
        json=build_transport_command(
            "getRoutes.php",
            {
                "sort": [{"fieldName": "name", "isDesc": True}],
                "take": 2,
            },
        ),
    )

    payload = response.json()
    assert [item["name"] for item in payload["data"]] == ["Экспресс", "Маршрут 2"]


async def test_routes_versioned_path_is_available(
    client: AsyncClient,
    routes: list[Route],
) -> None:
    response = await client.post(
        "/api/v1/getRoutes.php",
        json=build_transport_command("getRoutes.php", {"q": "Вокзал"}),
    )

    assert response.status_code == 200
    assert [item["name"] for item in response.json()["data"]] == ["Маршрут 1", "Экспресс"]


async def test_returns_routes_for_station(
    client: AsyncClient,
    routes: list[Route],
) -> None:
    response = await client.post(
        STATION_ROUTES_ENDPOINT,
        json=build_transport_command("getStationRoutes.php", {"sid": 10}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["name"] for item in payload["data"]] == ["Маршрут 1", "Маршрут 2"]
    assert payload["data"][0] == {
        "id": routes[0].id,
        "name": "Маршрут 1",
        "shortName": "1",
        "number": "1",
        "routeTypeId": 1,
        "routeRegularTypeId": 1,
        "isActive": 1,
        "length": 12.5,
        "duration": 45.0,
        "note": "Примечание",
    }


async def test_returns_route_by_id(client: AsyncClient, routes: list[Route]) -> None:
    response = await client.post(
        ROUTE_BY_ID_ENDPOINT,
        json=build_transport_command("getRouteById.php", {"id": routes[0].id}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert len(payload["data"]) == 1
    route = payload["data"][0]
    assert route["name"] == "Маршрут 1"
    assert route["shortName"] == "1"
    assert route["fromStation"] == "Вокзал"
    assert route["toStation"] == "Центр"
    assert route["type"] == "Автобус"
    assert route["companyName"] == "Перевозчик А"
    assert route["price"] == 30.0
    assert len(route["subroutes"]) == 1
    subroute = route["subroutes"][0]
    assert subroute["name"] == "Прямой"
    assert subroute["points"] == [
        {"lat": 61.0, "lng": 69.0},
        {"lat": 61.1, "lng": 69.1},
    ]
    assert subroute["stations"] == [
        {
            "id": subroute["stations"][0]["id"],
            "name": "Вокзал",
            "description": "Начало",
            "lat": 61.0,
            "lng": 69.0,
            "direction": 90,
        }
    ]


async def test_returns_all_routes_without_id(
    client: AsyncClient,
    routes: list[Route],
) -> None:
    response = await client.post(
        ROUTE_BY_ID_ENDPOINT,
        json=build_transport_command("getRouteById.php", {}),
    )

    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["name"] for item in payload["data"]] == [
        "Маршрут 1",
        "Маршрут 2",
        "Экспресс",
    ]


async def test_returns_empty_list_for_unknown_route(
    client: AsyncClient,
    routes: list[Route],
) -> None:
    response = await client.post(
        ROUTE_BY_ID_ENDPOINT,
        json=build_transport_command("getRouteById.php", {"id": 9999}),
    )

    payload = response.json()
    assert payload["r"] == "ok"
    assert payload["data"] == []


@pytest.mark.parametrize(
    ("endpoint", "command", "data"),
    [
        (ROUTES_ENDPOINT, "getRoutes.php", {}),
        (STATION_ROUTES_ENDPOINT, "getStationRoutes.php", {"sid": 10}),
        (ROUTE_BY_ID_ENDPOINT, "getRouteById.php", {"id": 1}),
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
async def test_rejects_invalid_credentials(
    client: AsyncClient,
    routes: list[Route],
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
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["data"] is None


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            {"ct": 26, "cd": "getRoutes.php", "reg": 86002},
            id="missing-token",
        ),
        pytest.param(
            build_transport_command("unknownCommand", {}),
            id="unknown-command",
        ),
        pytest.param(
            build_transport_command(
                "getRoutes.php",
                {"sort": [{"fieldName": "unknown", "isDesc": False}]},
            ),
            id="unknown-sort-field",
        ),
        pytest.param(
            build_transport_command("getRoutes.php", {"take": 1001}),
            id="take-too-large",
        ),
        pytest.param(
            build_transport_command("getStationRoutes.php", {}),
            id="missing-station-id",
        ),
    ],
)
async def test_rejects_invalid_payload(
    client: AsyncClient,
    routes: list[Route],
    body: dict[str, Any],
) -> None:
    endpoint = "/getRoutes.php"
    if body.get("cd") == "getStationRoutes.php":
        endpoint = STATION_ROUTES_ENDPOINT

    response = await client.post(endpoint, json=body)

    assert response.status_code == 422


async def test_rest_lists_routes(client: AsyncClient, routes: list[Route]) -> None:
    response = await client.get("/api/v1/routes", params={"q": "Центр"})

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Маршрут 1", "Маршрут 2"]


async def test_rest_sorts_routes(client: AsyncClient, routes: list[Route]) -> None:
    response = await client.get(
        "/api/v1/routes",
        params={"sort": "name", "order": "desc", "take": 1},
    )

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Экспресс"]


async def test_rest_returns_route(client: AsyncClient, routes: list[Route]) -> None:
    response = await client.get(f"/api/v1/routes/{routes[0].id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Маршрут 1"
    assert payload["subroutes"][0]["name"] == "Прямой"


async def test_rest_returns_geometry_for_all_routes(
    client: AsyncClient,
    routes: list[Route],
) -> None:
    response = await client.get("/api/v1/routes/geometry")

    assert response.status_code == 200
    payload = response.json()
    assert [item["name"] for item in payload] == [
        "Маршрут 1",
        "Маршрут 2",
        "Экспресс",
    ]
    assert payload[0]["subroutes"][0]["points"] == [
        {"lat": 61.0, "lng": 69.0},
        {"lat": 61.1, "lng": 69.1},
    ]
    assert payload[1]["subroutes"] == []


async def test_rest_returns_404_for_unknown_route(
    client: AsyncClient,
    routes: list[Route],
) -> None:
    response = await client.get("/api/v1/routes/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Маршрут не найден."


async def test_rest_lists_station_routes(client: AsyncClient, routes: list[Route]) -> None:
    response = await client.get("/api/v1/station-routes", params={"sid": 10})

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Маршрут 1", "Маршрут 2"]


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"order": "desc"}, id="missing-sid"),
        pytest.param({"sid": "x"}, id="invalid-sid"),
    ],
)
async def test_rest_station_routes_requires_valid_sid(
    client: AsyncClient,
    routes: list[Route],
    params: dict[str, str],
) -> None:
    response = await client.get("/api/v1/station-routes", params=params)

    assert response.status_code == 422


async def test_openapi_documents_route_paths(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (
        ROUTES_ENDPOINT,
        STATION_ROUTES_ENDPOINT,
        ROUTE_BY_ID_ENDPOINT,
        f"/api/v1{ROUTES_ENDPOINT}",
        f"/api/v1{STATION_ROUTES_ENDPOINT}",
        f"/api/v1{ROUTE_BY_ID_ENDPOINT}",
    ):
        assert path in paths
        assert "post" in paths[path]

    for path in (
        "/api/v1/routes",
        "/api/v1/routes/geometry",
        "/api/v1/routes/{route_id}",
        "/api/v1/station-routes",
    ):
        assert path in paths
        assert "get" in paths[path]
