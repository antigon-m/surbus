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

_FUZZY_STATION_DISTANCE = 3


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
    """Оставить в названии остановки только буквы и привести их к нижнему регистру.

    Пробелы, цифры, кавычки, дефисы и прочие знаки не участвуют в сравнении:
    «Ул. Ленина, 25» превращается в «улленина».
    """

    prepared = "".join(
        char for char in value if char.isalpha() or unicodedata.category(char).startswith("M")
    )
    text = unicodedata.normalize("NFKC", prepared).replace("ё", "е").replace("Ё", "Е")
    return "".join(char for char in text.casefold() if char.isalpha())


def _normalize_season_name(value: str) -> str:
    """Нормализовать название сезона, сохранив цифры и границы слов."""

    text = unicodedata.normalize("NFKC", value).replace("ё", "е").replace("Ё", "Е")
    text = text.casefold()
    text = re.sub(r"[^0-9a-zа-я]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _station_detail_key(value: str) -> str:
    """Оставить буквы и цифры — уточнение при совпадении только по буквам.

    Например, «Микрорайон 25» и «Микрорайон 26» после
    :func:`normalize_station_name` неразличимы. Цифры помогают выбрать точное
    название, если в справочнике есть несколько остановок с одинаковым
    буквенным составом.
    """

    prepared = "".join(
        char for char in value if char.isalnum() or unicodedata.category(char).startswith("M")
    )
    text = unicodedata.normalize("NFKC", prepared).replace("ё", "е").replace("Ё", "Е")
    return "".join(char for char in text.casefold() if char.isalnum())


def station_name_distance(left: str, right: str) -> int:
    """Посчитать расстояние Дамерау — Левенштейна между названиями.

    Учитываются вставки, удаления, замены и перестановки соседних букв.
    Чем меньше значение, тем ближе названия.
    """

    if left == right:
        return 0
    if not left:
        return len(right)
    if not right:
        return len(left)

    previous_previous: list[int] | None = None
    previous = list(range(len(right) + 1))
    for left_index, left_char in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_char in enumerate(right, start=1):
            cost = 0 if left_char == right_char else 1
            distance = min(
                previous[right_index] + 1,
                current[right_index - 1] + 1,
                previous[right_index - 1] + cost,
            )
            if (
                previous_previous is not None
                and left_index > 1
                and right_index > 1
                and left_char == right[right_index - 2]
                and left[left_index - 2] == right_char
            ):
                distance = min(distance, previous_previous[right_index - 2] + 1)
            current.append(distance)
        previous_previous, previous = previous, current
    return previous[-1]


def _differences_label(distance: int) -> str:
    """Подобрать форму слова «отличие» для отчёта импорта."""

    if distance % 10 == 1 and distance % 100 != 11:
        return "отличие"
    if distance % 10 in (2, 3, 4) and distance % 100 not in (12, 13, 14):
        return "отличия"
    return "отличий"


def _route_key(value: str) -> str:
    return value.strip().upper().replace("A", "А")


class ReferenceScheduleImportService:
    """Импорт локальных расписаний в ``ScheduleVariant``/``ReferenceSchedule``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._routes: dict[str, list[int]] = {}
        self._stations: dict[str, list[int]] = {}
        self._station_names: dict[str, str] = {}
        self._station_names_by_id: dict[int, str] = {}
        self._station_detail_keys: dict[int, str] = {}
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
        station_names: dict[str, str] = {}
        station_names_by_id: dict[int, str] = {}
        station_detail_keys: dict[int, str] = {}
        station_ids: set[int] = set()
        for station_id, name in await self._session.execute(select(Station.id, Station.name)):
            key = normalize_station_name(str(name))
            stations.setdefault(key, []).append(int(station_id))
            station_names.setdefault(key, str(name))
            station_names_by_id[int(station_id)] = str(name)
            station_detail_keys[int(station_id)] = _station_detail_key(str(name))
            station_ids.add(int(station_id))
        seasons = list(await self._session.scalars(select(Season)))
        self._routes = routes
        self._stations = stations
        self._station_names = station_names
        self._station_names_by_id = station_names_by_id
        self._station_detail_keys = station_detail_keys
        self._station_ids = station_ids
        self._season_by_name = {_normalize_season_name(item.name): item for item in seasons}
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
        season = self._season_by_name.get(_normalize_season_name(name))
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
        self._season_by_name[_normalize_season_name(name)] = season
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
        detail_key = _station_detail_key(name)
        detail_candidates = [
            station_id
            for station_id in candidates
            if self._station_detail_keys.get(station_id) == detail_key
        ]
        if len(detail_candidates) == 1:
            return detail_candidates[0]
        if candidates:
            report.errors.append(f"{location}: остановка «{name}» неоднозначна: id={candidates}")
            return None

        scored = sorted(
            (
                (station_name_distance(key, index_name), index_name, ids)
                for index_name, ids in self._stations.items()
            ),
            key=lambda item: (item[0], self._station_names.get(item[1], item[1])),
        )
        matches = [item for item in scored if item[0] <= _FUZZY_STATION_DISTANCE]
        if matches:
            best_distance = matches[0][0]
            best = [item for item in matches if item[0] == best_distance]
            if len(best) > 1:
                variants = ", ".join(
                    f"«{self._station_names.get(index_name, index_name)}» (id={ids})"
                    for _, index_name, ids in best
                )
                report.errors.append(f"{location}: остановка «{name}» неоднозначна: {variants}")
                return None
            _, best_key, best_ids = best[0]
            if len(best_ids) > 1:
                detail_matches = [
                    station_id
                    for station_id in best_ids
                    if self._station_detail_keys.get(station_id) == detail_key
                ]
                if len(detail_matches) == 1:
                    best_ids = detail_matches
                else:
                    report.errors.append(
                        f"{location}: остановка «{name}» неоднозначна: id={best_ids}"
                    )
                    return None
            matched_name = self._station_names_by_id.get(
                best_ids[0],
                self._station_names.get(best_key, best_key),
            )
            report.warnings.append(
                f"{location}: «{name}» сопоставлена с «{matched_name}» "
                f"(fuzzy: {best_distance} {_differences_label(best_distance)})"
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
            key=lambda index_name: (
                station_name_distance(key, index_name),
                self._station_names.get(index_name, index_name),
            ),
        )
        return [self._station_names.get(index_name, index_name) for index_name in scored[:limit]]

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
