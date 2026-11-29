"""Тесты импорта локальных xlsx-расписаний."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reference_schedule import ReferenceSchedule, ScheduleVariant, Season
from app.db.models.route import Route, RouteStation, RouteSubroute
from app.db.models.station import Station
from app.importers.reference_schedules.dto import service_minute
from app.importers.reference_schedules.parser import parse_workbook
from app.importers.reference_schedules.service import (
    ImportOptions,
    ReferenceScheduleImportService,
    normalize_station_name,
    station_name_distance,
)
from tests.schedule_builders import (
    build_night_schedule,
    build_schedule,
    build_schedule_with_stops,
)

pytestmark = pytest.mark.anyio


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


async def _seed(session: AsyncSession, station_names: list[str]) -> None:
    session.add(_route())
    for index, name in enumerate(station_names, 1):
        session.add(Station(id=index, name=name, lat=61.0 + index * 0.001, lng=73.0))
    session.add(
        Season(
            name="Зима 2026/2027",
            start_date=dt.date(2026, 9, 1),
            end_date=dt.date(2027, 4, 30),
        )
    )
    await session.commit()


def test_parser_finds_table_under_garbage(tmp_path: Path) -> None:
    path = build_schedule(tmp_path / "schedule.xlsx")

    parsed = parse_workbook(path)

    assert parsed.route_number == "45"
    assert parsed.plate == "А193АА"
    assert parsed.errors == ()
    assert len(parsed.trips) == 6
    first = parsed.trips[0]
    assert first.number == 1
    assert first.start_time == dt.time(5, 50)
    assert [stop.name for stop in first.stops] == [
        "Остановка 1",
        "Остановка 2",
        "Остановка 3",
    ]
    assert [stop.time for stop in first.stops] == [
        dt.time(5, 50),
        dt.time(6, 0),
        dt.time(6, 10),
    ]


def test_parser_rejects_hour_over_24(tmp_path: Path) -> None:
    path = build_schedule(tmp_path / "invalid.xlsx", invalid_time=True)

    parsed = parse_workbook(path)

    assert any(issue.code == "invalid_time" for issue in parsed.errors)
    assert any("25:10" in issue.message for issue in parsed.errors)


def test_parser_reads_time_and_text_and_day_flags(tmp_path: Path) -> None:
    path = build_schedule(tmp_path / "mixed.xlsx")

    parsed = parse_workbook(path)

    # В файле есть шапка «расписание на будние дни» — она задаёт флаг будней.
    assert all(trip.day_flags is not None for trip in parsed.trips)
    assert all(trip.day_flags.labor for trip in parsed.trips if trip.day_flags)
    assert parsed.trips[2].stops[0].time == dt.time(6, 20)


async def test_import_is_idempotent_and_keeps_flags(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    path = build_schedule(tmp_path / "schedule.xlsx")
    await _seed(session, ["Остановка 1", "Остановка 2", "Остановка 3"])
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(
        season_name="Зима 2026/2027",
        season_start=dt.date(2026, 9, 1),
        season_end=dt.date(2027, 4, 30),
    )

    report = await service.import_workbook(path, options)
    await session.commit()

    assert report.ok
    assert report.trips == 6
    assert report.variants_created == 6
    assert report.reference_inserted == 18
    variants = list(await session.scalars(select(ScheduleVariant)))
    assert len(variants) == 6
    assert all(variant.is_for_labor_days for variant in variants)
    assert await session.scalar(select(func.count()).select_from(ReferenceSchedule)) == 18

    again = await service.import_workbook(path, options)
    await session.commit()

    assert again.ok
    assert again.variants_created == 0
    assert again.variants_reused == 6
    assert again.reference_inserted == 0
    assert again.reference_skipped == 18


async def test_import_rejects_unknown_station_without_partial_write(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    path = build_schedule(tmp_path / "schedule.xlsx")
    await _seed(session, ["Совсем другая остановка"])
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(
        season_name="Зима 2026/2027",
        season_start=dt.date(2026, 9, 1),
        season_end=dt.date(2027, 4, 30),
    )

    report = await service.import_workbook(path, options)
    await session.commit()

    assert not report.ok
    assert any("не найдена" in error for error in report.errors)
    assert await session.scalar(select(func.count()).select_from(ScheduleVariant)) == 0


async def test_import_allows_night_trip_with_0300_day_start(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    path = build_night_schedule(tmp_path / "night.xlsx")
    await _seed(session, ["Остановка 1", "Остановка 2"])
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(
        season_name="Зима 2026/2027",
        season_start=dt.date(2026, 9, 1),
        season_end=dt.date(2027, 4, 30),
    )

    report = await service.import_workbook(path, options)
    await session.commit()

    assert report.ok
    variant = await session.scalar(select(ScheduleVariant))
    assert variant is not None
    times = list(
        await session.scalars(
            select(ReferenceSchedule.time)
            .where(ReferenceSchedule.trip_id == variant.id)
            .order_by(ReferenceSchedule.time)
        )
    )
    assert times == [dt.time(0, 10), dt.time(23, 50)]
    assert service_minute(dt.time(23, 50)) < service_minute(dt.time(0, 10))


def test_normalize_station_name_keeps_only_letters() -> None:
    assert normalize_station_name("Ул. Ленина, 25-А") == "улленинаа"
    assert normalize_station_name("  МКР «25» ") == "мкр"
    assert normalize_station_name("Ёлка") == "елка"


def test_station_name_distance_counts_edits_and_transpositions() -> None:
    assert station_name_distance("университет", "университет") == 0
    assert station_name_distance("университет", "университетт") == 1
    assert station_name_distance("университет", "университе") == 1
    assert station_name_distance("аэропорт", "аэрапорт") == 1
    assert station_name_distance("рынок", "рынко") == 1
    assert station_name_distance("университет", "универ") > 3


async def test_import_matches_station_names_with_up_to_three_differences(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    await _seed(
        session,
        ["Университет", "Поликлиника", "Аэропорт", "Центральный рынок"],
    )
    path = build_schedule_with_stops(
        tmp_path / "fuzzy.xlsx",
        ["Университетт", "Поликленика", "Аэропрт", "Центральный рынко"],
    )
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(season_name="Зима 2026/2027")

    report = await service.import_workbook(path, options)
    await session.commit()

    assert report.ok
    assert report.trips == 1
    assert report.variants_created == 1
    assert report.reference_inserted == 4
    assert len([warning for warning in report.warnings if "fuzzy" in warning]) == 4
    variant = await session.scalar(select(ScheduleVariant))
    assert variant is not None
    station_ids = list(
        await session.scalars(
            select(ReferenceSchedule.station_id)
            .where(ReferenceSchedule.trip_id == variant.id)
            .order_by(ReferenceSchedule.time)
        )
    )
    assert station_ids == [1, 2, 3, 4]


async def test_import_rejects_station_with_more_than_three_differences(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    await _seed(session, ["Университет", "Аэропорт"])
    path = build_schedule_with_stops(
        tmp_path / "far.xlsx",
        ["Универ", "Аэропорт"],
    )
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(season_name="Зима 2026/2027")

    report = await service.import_workbook(path, options)
    await session.commit()

    assert not report.ok
    assert any("не найдена" in error for error in report.errors)
    assert await session.scalar(select(func.count()).select_from(ScheduleVariant)) == 0


async def test_import_rejects_ambiguous_fuzzy_match(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    await _seed(session, ["Аэропорт", "Аэропорты", "Университет"])
    path = build_schedule_with_stops(
        tmp_path / "ambiguous.xlsx",
        ["Аэропортт", "Университет"],
    )
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(season_name="Зима 2026/2027")

    report = await service.import_workbook(path, options)
    await session.commit()

    assert not report.ok
    assert any("неоднозначна" in error for error in report.errors)
    assert await session.scalar(select(func.count()).select_from(ScheduleVariant)) == 0


async def test_import_ignores_spaces_digits_and_punctuation_in_station_names(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    await _seed(session, ["Микрорайон 25", "Университет"])
    path = build_schedule_with_stops(
        tmp_path / "normalized.xlsx",
        ["Микрорайон №25", "Университет"],
    )
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(season_name="Зима 2026/2027")

    report = await service.import_workbook(path, options)
    await session.commit()

    assert report.ok
    assert report.reference_inserted == 2
    assert [warning for warning in report.warnings if "fuzzy" in warning] == []
    variant = await session.scalar(select(ScheduleVariant))
    assert variant is not None
    station_ids = list(
        await session.scalars(
            select(ReferenceSchedule.station_id)
            .where(ReferenceSchedule.trip_id == variant.id)
            .order_by(ReferenceSchedule.time)
        )
    )
    assert station_ids == [1, 2]


async def test_import_uses_route_direction_for_duplicate_station_names(
    session: AsyncSession,
    tmp_path: Path,
) -> None:
    """Одинаковые названия в разных направлениях различаются по геометрии."""

    session.add(_route())
    session.add_all(
        [
            Station(id=1, name="Аэропорт", lat=61.0, lng=73.0),
            Station(id=2, name="Университет", lat=61.1, lng=73.1),
            Station(id=3, name="Университет", lat=61.2, lng=73.2),
            Station(id=4, name="Речной порт", lat=61.3, lng=73.3),
            Season(
                name="Зима 2026/2027",
                start_date=dt.date(2026, 9, 1),
                end_date=dt.date(2027, 4, 30),
            ),
            RouteSubroute(id=1, route_id=201, name="Аэропорт — Речной порт"),
            RouteSubroute(id=2, route_id=201, name="Речной порт — Аэропорт"),
            RouteStation(
                subroute_id=1,
                name="Аэропорт",
                description="",
                lat=61.0,
                lng=73.0,
                direction=0,
            ),
            RouteStation(
                subroute_id=1,
                name="Университет",
                description="",
                lat=61.1,
                lng=73.1,
                direction=0,
            ),
            RouteStation(
                subroute_id=1,
                name="Речной порт",
                description="",
                lat=61.3,
                lng=73.3,
                direction=0,
            ),
            RouteStation(
                subroute_id=2,
                name="Речной порт",
                description="",
                lat=61.3,
                lng=73.3,
                direction=180,
            ),
            RouteStation(
                subroute_id=2,
                name="Университет",
                description="",
                lat=61.2,
                lng=73.2,
                direction=180,
            ),
            RouteStation(
                subroute_id=2,
                name="Аэропорт",
                description="",
                lat=61.0,
                lng=73.0,
                direction=180,
            ),
        ]
    )
    await session.commit()
    service = ReferenceScheduleImportService(session)
    options = ImportOptions(season_name="Зима 2026/2027")

    forward = await service.import_workbook(
        build_schedule_with_stops(
            tmp_path / "forward.xlsx",
            ["Аэропорт", "Университет", "Речной порт"],
            start=dt.time(8, 0),
        ),
        options,
    )
    await session.commit()
    reverse = await service.import_workbook(
        build_schedule_with_stops(
            tmp_path / "reverse.xlsx",
            ["Речной порт", "Университет", "Аэропорт"],
            start=dt.time(9, 0),
        ),
        options,
    )
    await session.commit()

    assert forward.ok and reverse.ok
    variants = list(
        await session.scalars(select(ScheduleVariant).order_by(ScheduleVariant.start_time))
    )
    assert len(variants) == 2
    forward_ids = list(
        await session.scalars(
            select(ReferenceSchedule.station_id)
            .where(ReferenceSchedule.trip_id == variants[0].id)
            .order_by(ReferenceSchedule.time)
        )
    )
    reverse_ids = list(
        await session.scalars(
            select(ReferenceSchedule.station_id)
            .where(ReferenceSchedule.trip_id == variants[1].id)
            .order_by(ReferenceSchedule.time)
        )
    )
    assert forward_ids == [1, 2, 4]
    assert reverse_ids == [4, 3, 1]
