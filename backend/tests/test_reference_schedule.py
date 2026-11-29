"""Тесты доменной модели эталонных расписаний.

Актуальные модели: ``Season`` → ``ScheduleVariant`` → ``ReferenceSchedule``.
``Trip`` и ``TripVariant`` сохранены для обратной совместимости, но новые
расписания на них не ссылаются.
"""

import datetime as dt

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.reference_schedule import (
    ReferenceSchedule,
    ReferenceTime,
    ScheduleVariant,
    Season,
)
from app.db.models.route import Route
from app.db.models.station import Station

pytestmark = pytest.mark.anyio

START_TIME = dt.time(7, 30)
STOP_TIME = dt.time(7, 45)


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


async def _seed(session: AsyncSession) -> tuple[ScheduleVariant, Station]:
    route = _route()
    station = Station(id=1, name="Вокзал", lat=61.0, lng=73.0)
    season = Season(
        id=1,
        name="Зима 2026/2027",
        start_date=dt.date(2026, 9, 1),
        end_date=dt.date(2027, 4, 30),
    )
    session.add_all([route, station, season])
    await session.flush()

    variant = ScheduleVariant(
        id=100,
        route_id=route.id,
        start_time=START_TIME,
        season_id=season.id,
        is_for_labor_days=True,
        is_for_saturdays=False,
        is_for_sundays_holydays=False,
    )
    session.add(variant)
    await session.flush()

    session.add(ReferenceSchedule(trip_id=variant.id, station_id=station.id, time=STOP_TIME))
    await session.commit()
    return variant, station


async def test_reference_schedule_links_schedule_variant_and_station(
    session: AsyncSession,
) -> None:
    variant, station = await _seed(session)

    loaded = await session.scalar(
        select(ReferenceSchedule).options(
            selectinload(ReferenceSchedule.schedule_variant).selectinload(ScheduleVariant.season),
            selectinload(ReferenceSchedule.station),
        )
    )

    assert loaded is not None
    assert loaded.schedule_variant.id == variant.id
    assert loaded.schedule_variant.start_time == START_TIME
    assert loaded.schedule_variant.is_for_labor_days is True
    assert loaded.schedule_variant.season.name == "Зима 2026/2027"
    assert loaded.station.id == station.id
    assert loaded.station.name == "Вокзал"
    assert loaded.time == STOP_TIME


async def test_season_keeps_variants_and_dates(session: AsyncSession) -> None:
    variant, _ = await _seed(session)

    season = await session.scalar(select(Season).options(selectinload(Season.variants)))

    assert season is not None
    assert season.start_date == dt.date(2026, 9, 1)
    assert season.end_date == dt.date(2027, 4, 30)
    assert [item.id for item in season.variants] == [variant.id]


async def test_deleting_schedule_variant_removes_reference_schedule(
    session: AsyncSession,
) -> None:
    variant, _ = await _seed(session)

    await session.delete(variant)
    await session.commit()

    count = await session.scalar(select(func.count()).select_from(ReferenceSchedule))
    assert count == 0


def test_reference_schedule_time_binds_as_timestamp() -> None:
    """Время привязывается к legacy timestamp-колонке как datetime."""

    column_type = ReferenceSchedule.__table__.c.time.type
    assert isinstance(column_type, ReferenceTime)
    bound = column_type.process_bind_param(dt.time(5, 50), None)
    assert bound == dt.datetime(2000, 1, 1, 5, 50)
    assert column_type.process_result_value(bound, None) == dt.time(5, 50)
