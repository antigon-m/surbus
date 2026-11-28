"""Тесты доменной модели эталонных расписаний.

Модели ``DayType``, ``Trip``, ``TripVariant`` и ``ReferenceSchedule``
описывают плановые расписания: рейс → варианты → времена прохождения
остановок. Тесты проверяют связи и каскадное удаление.
"""

import datetime as dt

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.reference_schedule import (
    DayType,
    ReferenceSchedule,
    Trip,
    TripVariant,
)
from app.db.models.route import Route
from app.db.models.station import Station

pytestmark = pytest.mark.anyio

START_TIME = dt.datetime(2026, 11, 28, 7, 30)
STOP_TIME = dt.datetime(2026, 11, 28, 7, 45)


def _route() -> Route:
    return Route(
        id=480,
        name="Маршрут №61",
        number="61",
        route_type_id=1,
        short_name="А-61",
        from_station="Вокзал",
        to_station="Центр",
        type="А",
        route_regular_type_id=1,
        is_active=1,
        length=0.0,
        duration=0.0,
        company_name="",
        price=0.0,
    )


async def _seed(session: AsyncSession) -> tuple[TripVariant, Station]:
    route = _route()
    station = Station(id=1, name="Вокзал", lat=61.0, lng=73.0)
    day_type = DayType(id=1, name="Будни")
    trip = Trip(id=10)
    session.add_all([route, station, day_type, trip])
    await session.flush()

    variant = TripVariant(
        id=100,
        route_id=route.id,
        trip_id=trip.id,
        day_type_id=day_type.id,
        start_time=START_TIME,
    )
    session.add(variant)
    await session.flush()

    session.add(ReferenceSchedule(trip_id=variant.id, station_id=station.id, time=STOP_TIME))
    await session.commit()
    return variant, station


async def test_reference_schedule_links_trip_variant_and_station(
    session: AsyncSession,
) -> None:
    variant, station = await _seed(session)

    loaded = await session.scalar(
        select(ReferenceSchedule).options(
            selectinload(ReferenceSchedule.trip_variant).selectinload(TripVariant.day_type),
            selectinload(ReferenceSchedule.station),
        )
    )

    assert loaded is not None
    assert loaded.trip_variant.id == variant.id
    assert loaded.trip_variant.start_time == START_TIME
    assert loaded.trip_variant.day_type.name == "Будни"
    assert loaded.station.id == station.id
    assert loaded.station.name == "Вокзал"
    assert loaded.time == STOP_TIME


async def test_deleting_trip_variant_removes_reference_schedule(
    session: AsyncSession,
) -> None:
    variant, _ = await _seed(session)

    await session.delete(variant)
    await session.commit()

    count = await session.scalar(select(func.count()).select_from(ReferenceSchedule))
    assert count == 0
