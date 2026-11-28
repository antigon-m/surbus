"""Загрузка разобранных расписаний в эталонные таблицы.

Импорт не ведёт таблицу файлов и ничего не удаляет: он находит или создаёт
``ScheduleVariant`` и добавляет недостающие записи ``ReferenceSchedule``.
Существующие записи пропускаются, поэтому ручные правки не затираются.
"""

from __future__ import annotations

import datetime as dt
import itertools
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.reference_schedule import ReferenceSchedule, ScheduleVariant, Season
from app.db.models.route import Route
from app.db.models.station import Station
from app.importers.reference_schedules.dto import (
    DayFlags,
    ParsedTrip,
    ParsedWorkbook,
    service_minute,
)
from app.importers.reference_schedules.parser import parse_workbook

_ABBREVIATIONS: tuple[tuple[str, str], ...] = (
    (r"\\bж\\s*/\\s*д\\b|\\bжд\\b|\\bж-д\\b", "железнодорожный"),
    (r"\\bм-н\\b|\\bмкр\\b|\\bмикрорайон\\b", "микрорайон"),
    (r"\\bпос\\.?\\b|\\bп\\.\\b", "поселок"),
    (r"\\bпр-т\\b|\\bпр\\.?\\b", "проспект"),
    (r"\\bул\\.?\\b", "улица"),
)


@dataclass(slots=True)
class ImportOptions:
    """Параметры импорта."""

    season_name: str | None = None
    season_start: dt.date | None = None
    season_end: dt.date | None = None
    route_number: str | None = None
    default_flags: DayFlags = field(default_factory=lambda: DayFlags(labor=True))
    station_map: dict[str, int] = field(default_factory=dict)
    dry_run: bool = False
    strict: bool = False


@dataclass(slots=True)
class WorkbookReport:
    """Отчёт по одному файлу."""

    path: Path
    route_number: str | None = None
    plate: str | None = None
    season_name: str | None = None
    trips: int = 0
    variants_created: int = 0
    variants_reused: int = 0
    reference_inserted: int = 0
    reference_skipped: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Импорт завершился без ошибок."""

        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        """Представить отчёт как JSON-совместимый словарь."""

        return {
            "path": str(self.path),
            "route_number": self.route_number,
            "plate": self.plate,
            "season_name": self.season_name,
            "trips": self.trips,
            "variants_created": self.variants_created,
            "variants_reused": self.variants_reused,
            "reference_inserted": self.reference_inserted,
            "reference_skipped": self.reference_skipped,
            "errors": self.errors,
            "warnings": self.warnings,
        }


@dataclass(frozen=True, slots=True)
class _PlannedTrip:
    trip: ParsedTrip
    flags: DayFlags
    stations: tuple[tuple[int, dt.time], ...]


def normalize_station_name(value: str) -> str:
    """Нормализовать название остановки для сопоставления."""

    text = unicodedata.normalize("NFKC", value).replace("ё", "е").replace("Ё", "Е")
    text = text.casefold()
    text = re.sub(r"[«»\"'`]", " ", text)
    for pattern, replacement in _ABBREVIATIONS:
        text = re.sub(pattern, replacement, text)
    text = re.sub(r"[^0-9a-zа-я]+", " ", text)
    return re.sub(r"\\s+", " ", text).strip()


def _route_key(value: str) -> str:
    return value.strip().upper().replace("A", "А")


class ReferenceScheduleImportService:
    """Импорт локальных расписаний в ``ScheduleVariant``/``ReferenceSchedule``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._routes: dict[str, list[int]] = {}
        self._stations: dict[str, list[int]] = {}
        self._station_ids: set[int] = set()
        self._season_by_name: dict[str, Season] = {}
        self._station_aliases: dict[str, int] = {}
        self._loaded = False

    async def import_workbook(
        self,
        path: str | Path,
        options: ImportOptions | None = None,
    ) -> WorkbookReport:
        """Разобрать и импортировать один xlsx-файл."""

        opts = options or ImportOptions()
        parsed = parse_workbook(path)
        report = WorkbookReport(
            path=parsed.path,
            route_number=parsed.route_number,
            plate=parsed.plate,
            season_name=opts.season_name or parsed.season_name,
        )
        report.warnings.extend(_format_issue(issue) for issue in parsed.warnings)
        report.errors.extend(_format_issue(issue) for issue in parsed.errors)

        if parsed.errors:
            return report
        if opts.strict and parsed.warnings:
            report.errors.append("Импорт остановлен: есть предупреждения (--strict)")
            return report

        self._station_aliases = {
            normalize_station_name(raw): station_id for raw, station_id in opts.station_map.items()
        }
        await self._load_catalog()
        route_id = self._resolve_route(parsed, opts, report)
        if route_id is None:
            return report

        planned: list[_PlannedTrip] = []
        for trip in parsed.trips:
            flags = trip.day_flags or opts.default_flags
            if not flags.any():
                report.errors.append(
                    f"{trip.location}: не указан ни один тип дня "
                    "(задайте --days или шапку расписания)"
                )
                continue
            stations = self._resolve_trip_stations(trip, report)
            if stations is None:
                continue
            planned.append(_PlannedTrip(trip, flags, stations))

        report.trips = len(planned)
        if opts.strict and report.warnings:
            report.errors.append("Импорт остановлен: есть предупреждения (--strict)")
        if report.errors:
            return report

        season = await self._resolve_season(parsed, opts, report)
        if season is None or report.errors:
            return report

        if opts.dry_run:
            await self._count_planned(route_id, season, planned, report)
            return report

        await self._write(route_id, season, planned, report)
        return report

    async def _load_catalog(self) -> None:
        if self._loaded:
            return
        routes: dict[str, list[int]] = {}
        for route_id, number in await self._session.execute(select(Route.id, Route.number)):
            routes.setdefault(_route_key(str(number)), []).append(int(route_id))
        stations: dict[str, list[int]] = {}
        station_ids: set[int] = set()
        for station_id, name in await self._session.execute(select(Station.id, Station.name)):
            key = normalize_station_name(str(name))
            stations.setdefault(key, []).append(int(station_id))
            station_ids.add(int(station_id))
        seasons = list(await self._session.scalars(select(Season)))
        self._routes = routes
        self._stations = stations
        self._station_ids = station_ids
        self._season_by_name = {normalize_station_name(item.name): item for item in seasons}
        self._loaded = True

    def _resolve_route(
        self,
        parsed: ParsedWorkbook,
        opts: ImportOptions,
        report: WorkbookReport,
    ) -> int | None:
        number = opts.route_number or parsed.route_number
        report.route_number = number
        if not number:
            report.errors.append("Не удалось определить номер маршрута")
            return None
        candidates = self._routes.get(_route_key(number), [])
        if not candidates:
            report.errors.append(f"Маршрут «{number}» не найден в БД")
            return None
        if len(candidates) > 1:
            report.errors.append(f"Маршрут «{number}» неоднозначен: id={candidates}")
            return None
        return candidates[0]

    async def _resolve_season(
        self,
        parsed: ParsedWorkbook,
        opts: ImportOptions,
        report: WorkbookReport,
    ) -> Season | None:
        name = opts.season_name or parsed.season_name
        start = opts.season_start or parsed.season_start
        end = opts.season_end or parsed.season_end
        report.season_name = name
        if not name:
            report.errors.append("Не удалось определить сезон")
            return None
        season = self._season_by_name.get(normalize_station_name(name))
        if season is not None:
            return season
        if start is None or end is None:
            report.errors.append(f"Сезон «{name}» не найден; укажите --season-start и --season-end")
            return None
        if start > end:
            report.errors.append(f"Некорректный период сезона: {start} > {end}")
            return None
        if opts.dry_run:
            return Season(name=name, start_date=start, end_date=end)
        season = Season(name=name, start_date=start, end_date=end)
        self._session.add(season)
        await self._session.flush()
        self._season_by_name[normalize_station_name(name)] = season
        return season

    def _resolve_trip_stations(
        self,
        trip: ParsedTrip,
        report: WorkbookReport,
    ) -> tuple[tuple[int, dt.time], ...] | None:
        result: list[tuple[int, dt.time]] = []
        for stop in trip.stops:
            station_id = self._resolve_station(stop.name, report, trip.location)
            if station_id is None:
                return None
            result.append((station_id, stop.time))
        for previous, current in itertools.pairwise(result):
            if service_minute(current[1]) <= service_minute(previous[1]):
                report.errors.append(
                    f"{trip.location}: время {current[1]:%H:%M} не позже {previous[1]:%H:%M}"
                )
                return None
        return tuple(result)

    def _resolve_station(
        self,
        name: str,
        report: WorkbookReport,
        location: str | None,
    ) -> int | None:
        key = normalize_station_name(name)
        mapped = self._station_aliases.get(key)
        if mapped is not None:
            if mapped in self._station_ids:
                return mapped
            report.warnings.append(
                f"{location}: station-map ссылается на id={mapped}, но его нет в БД"
            )
        candidates = self._stations.get(key, [])
        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            report.errors.append(f"{location}: остановка «{name}» неоднозначна: id={candidates}")
            return None

        scored = sorted(
            (
                (SequenceMatcher(None, key, index_name).ratio(), index_name, ids)
                for index_name, ids in self._stations.items()
            ),
            reverse=True,
        )
        if scored:
            best_ratio, best_name, best_ids = scored[0]
            second_ratio = scored[1][0] if len(scored) > 1 else 0.0
            if best_ratio >= 0.85 and best_ratio - second_ratio >= 0.05 and len(best_ids) == 1:
                report.warnings.append(
                    f"{location}: «{name}» сопоставлена с «{best_name}» (fuzzy {best_ratio:.2f})"
                )
                return best_ids[0]
        suggestions = self._suggest_stations(key, limit=3)
        report.errors.append(
            f"{location}: остановка «{name}» не найдена; похожие: {', '.join(suggestions) or '—'}"
        )
        return None

    def _suggest_stations(self, key: str, *, limit: int) -> list[str]:
        scored = sorted(
            self._stations,
            key=lambda item: SequenceMatcher(None, key, item).ratio(),
            reverse=True,
        )
        return scored[:limit]

    async def _count_planned(
        self,
        route_id: int,
        season: Season,
        planned: list[_PlannedTrip],
        report: WorkbookReport,
    ) -> None:
        for item in planned:
            variant = await self._find_variant(route_id, season, item)
            if variant is None:
                report.variants_created += 1
                report.reference_inserted += len(item.stations)
                continue
            report.variants_reused += 1
            existing = await self._existing_keys(variant.id)
            for station_id, moment in item.stations:
                if (station_id, moment) in existing:
                    report.reference_skipped += 1
                else:
                    report.reference_inserted += 1

    async def _write(
        self,
        route_id: int,
        season: Season,
        planned: list[_PlannedTrip],
        report: WorkbookReport,
    ) -> None:
        for item in planned:
            variant = await self._find_variant(route_id, season, item)
            if variant is None:
                variant = ScheduleVariant(
                    route_id=route_id,
                    season_id=season.id,
                    start_time=item.trip.start_time,
                    is_for_labor_days=item.flags.labor,
                    is_for_saturdays=item.flags.saturday,
                    is_for_sundays_holydays=item.flags.sunday_holiday,
                )
                self._session.add(variant)
                await self._session.flush()
                report.variants_created += 1
            else:
                report.variants_reused += 1
            existing = await self._existing_keys(variant.id)
            for station_id, moment in item.stations:
                key = (station_id, moment)
                if key in existing:
                    report.reference_skipped += 1
                    continue
                self._session.add(
                    ReferenceSchedule(
                        trip_id=variant.id,
                        station_id=station_id,
                        time=moment,
                    )
                )
                existing.add(key)
                report.reference_inserted += 1
            await self._session.flush()

    async def _find_variant(
        self,
        route_id: int,
        season: Season,
        item: _PlannedTrip,
    ) -> ScheduleVariant | None:
        if season.id is None:
            return None
        return await self._session.scalar(
            select(ScheduleVariant).where(
                ScheduleVariant.route_id == route_id,
                ScheduleVariant.season_id == season.id,
                ScheduleVariant.start_time == item.trip.start_time,
                ScheduleVariant.is_for_labor_days.is_(item.flags.labor),
                ScheduleVariant.is_for_saturdays.is_(item.flags.saturday),
                ScheduleVariant.is_for_sundays_holydays.is_(item.flags.sunday_holiday),
            )
        )

    async def _existing_keys(self, variant_id: int) -> set[tuple[int, dt.time]]:
        rows = await self._session.execute(
            select(ReferenceSchedule.station_id, ReferenceSchedule.time).where(
                ReferenceSchedule.trip_id == variant_id
            )
        )
        return {(int(station_id), moment) for station_id, moment in rows}


def _format_issue(issue: Any) -> str:
    location = f"{issue.location}: " if issue.location else ""
    return f"{location}{issue.message}"
