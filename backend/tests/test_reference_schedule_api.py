"""Тесты REST-API эталонных расписаний."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reference_schedule import Season
from app.db.models.route import Route
from app.db.models.station import Station
from tests.schedule_builders import build_schedule

pytestmark = pytest.mark.anyio

BASE = "/api/v1/reference-schedules"


def _route() -> Route:
    return Route(
        id=201,
        name="Маршрут №45",
        number="45",
        route_type_id=1,
        short_name="А-45",
        from_station="Ж/д вокзал",
        to_station="м-н Москва",
        type="А",
        route_regular_type_id=1,
        is_active=1,
        length=13.0,
        duration=65.0,
        company_name="",
        price=0.0,
        tags={},
    )


async def _seed(session: AsyncSession) -> None:
    session.add(_route())
    for index, name in enumerate(("Остановка 1", "Остановка 2", "Остановка 3"), 1):
        session.add(Station(id=index, name=name, lat=61.0 + index * 0.001, lng=73.0))
    session.add(
        Season(
            name="Зима 2026/2027",
            start_date=dt.date(2026, 9, 1),
            end_date=dt.date(2027, 4, 30),
        )
    )
    await session.commit()


async def test_seasons_crud(client: AsyncClient, session: AsyncSession) -> None:
    await _seed(session)

    created = await client.post(
        f"{BASE}/seasons",
        json={
            "name": "Лето 2026",
            "startDate": "2026-06-01",
            "endDate": "2026-08-31",
        },
    )
    assert created.status_code == 201
    assert created.json()["startDate"] == "2026-06-01"
    season_id = created.json()["id"]

    listed = await client.get(f"{BASE}/seasons")
    assert listed.status_code == 200
    assert [item["name"] for item in listed.json()] == ["Зима 2026/2027", "Лето 2026"]

    updated = await client.patch(
        f"{BASE}/seasons/{season_id}",
        json={"name": "Лето 2026 (изм.)"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Лето 2026 (изм.)"

    deleted = await client.delete(f"{BASE}/seasons/{season_id}")
    assert deleted.status_code == 204
    missing = await client.get(f"{BASE}/seasons/{season_id}")
    assert missing.status_code == 404


async def test_variant_and_stops_crud(client: AsyncClient, session: AsyncSession) -> None:
    await _seed(session)

    created = await client.post(
        f"{BASE}/variants",
        json={
            "routeId": 201,
            "seasonId": 1,
            "startTime": "05:50",
            "isForLaborDays": True,
        },
    )
    assert created.status_code == 201
    assert created.json()["routeId"] == 201
    assert created.json()["startTime"] == "05:50:00"
    variant_id = created.json()["id"]

    listed = await client.get(
        f"{BASE}/variants",
        params={"routeId": 201, "seasonId": 1, "labor": True},
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [variant_id]

    duplicate = await client.post(
        f"{BASE}/variants",
        json={
            "routeId": 201,
            "seasonId": 1,
            "startTime": "05:50",
            "isForLaborDays": True,
        },
    )
    assert duplicate.status_code == 409

    no_days = await client.post(
        f"{BASE}/variants",
        json={"routeId": 201, "seasonId": 1, "startTime": "06:10"},
    )
    assert no_days.status_code == 422

    replaced = await client.put(
        f"{BASE}/variants/{variant_id}/stops",
        json={
            "entries": [
                {"stationId": 1, "time": "23:50"},
                {"stationId": 2, "time": "00:10"},
                {"stationId": 3, "time": "00:40"},
            ]
        },
    )
    assert replaced.status_code == 200
    assert [item["time"] for item in replaced.json()] == ["23:50:00", "00:10:00", "00:40:00"]

    added = await client.post(
        f"{BASE}/variants/{variant_id}/stops",
        json={"stationId": 1, "time": "01:10"},
    )
    assert added.status_code == 201
    stops = await client.get(f"{BASE}/variants/{variant_id}/stops")
    assert [item["time"] for item in stops.json()] == [
        "23:50:00",
        "00:10:00",
        "00:40:00",
        "01:10:00",
    ]

    deleted = await client.delete(
        f"{BASE}/variants/{variant_id}/stops/2",
        params={"time": "00:10"},
    )
    assert deleted.status_code == 204
    stops = await client.get(f"{BASE}/variants/{variant_id}/stops")
    assert [item["time"] for item in stops.json()] == [
        "23:50:00",
        "00:40:00",
        "01:10:00",
    ]

    detail = await client.get(f"{BASE}/variants/{variant_id}")
    assert detail.status_code == 200
    assert detail.json()["stops"][0]["stationName"] == "Остановка 1"
    assert detail.json()["stops"][0]["variantId"] == variant_id

    patched = await client.patch(
        f"{BASE}/variants/{variant_id}",
        json={"startTime": "06:10", "isForSaturdays": True},
    )
    assert patched.status_code == 200
    assert patched.json()["startTime"] == "06:10:00"
    assert patched.json()["isForSaturdays"] is True

    deleted = await client.delete(f"{BASE}/variants/{variant_id}")
    assert deleted.status_code == 204
    missing = await client.get(f"{BASE}/variants/{variant_id}")
    assert missing.status_code == 404


async def test_invalid_time_and_unknown_station(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    await _seed(session)
    variant = await client.post(
        f"{BASE}/variants",
        json={
            "routeId": 201,
            "seasonId": 1,
            "startTime": "05:50",
            "isForLaborDays": True,
        },
    )
    variant_id = variant.json()["id"]

    invalid = await client.put(
        f"{BASE}/variants/{variant_id}/stops",
        json={"entries": [{"stationId": 1, "time": "25:10"}]},
    )
    assert invalid.status_code == 422

    unknown = await client.put(
        f"{BASE}/variants/{variant_id}/stops",
        json={"entries": [{"stationId": 999, "time": "05:50"}]},
    )
    assert unknown.status_code == 404

    duplicate = await client.put(
        f"{BASE}/variants/{variant_id}/stops",
        json={
            "entries": [
                {"stationId": 1, "time": "05:50"},
                {"stationId": 1, "time": "05:50"},
            ]
        },
    )
    assert duplicate.status_code == 409


async def test_import_endpoint(
    client: AsyncClient,
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    await _seed(session)
    path = build_schedule(tmp_path / "schedule.xlsx")
    content = path.read_bytes()

    response = await client.post(
        f"{BASE}/import",
        files={
            "files": (
                "schedule.xlsx",
                content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={
            "season": "Зима 2026/2027",
            "season_start": "2026-09-01",
            "season_end": "2027-04-30",
            "days": "labor",
        },
    )

    assert response.status_code == 200
    report = response.json()[0]
    assert report["routeNumber"] == "45"
    assert report["trips"] == 6
    assert report["variantsCreated"] == 6
    assert report["errors"] == []

    wrong_format = await client.post(
        f"{BASE}/import",
        files={"files": ("schedule.txt", b"not an xlsx", "text/plain")},
    )
    assert wrong_format.status_code == 422
