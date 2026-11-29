"""Разбор xlsx с локальными расписаниями.

Парсер не опирается на фиксированные строки и колонки: он ищет таблицы по
парам «время — остановка», поэтому мусор сверху, сдвиг таблицы, несколько
таблиц на листе и объединённые ячейки не мешают разбору.
"""

from __future__ import annotations

import datetime as dt
import itertools
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.importers.reference_schedules.dto import (
    DayFlags,
    Issue,
    ParsedStop,
    ParsedTrip,
    ParsedWorkbook,
    service_minute,
)

_TIME_RE = re.compile(r"^\s*(\d{1,2})\s*([:.\-])\s*(\d{2})(?:\s*:\s*(\d{2}))?\s*([^\d\s].*)?$")
_DATE_RE = re.compile(r"\d{1,2}[.]\d{1,2}[.]\d{2,4}")
_ROUTE_RE = re.compile(r"маршрут\s*№\s*([0-9]+[А-ЯA-Z]?)", re.IGNORECASE)
_PLATE_RE = re.compile(r"автобус\s*([А-ЯA-Z]\d{3}[А-ЯA-Z]{2})", re.IGNORECASE)
_FILENAME_PLATE_RE = re.compile(r"([А-ЯA-Z]\d{3}[А-ЯA-Z]{2})", re.IGNORECASE)
_PERIOD_RE = re.compile(
    r"с\s*(\d{1,2})[.](\d{1,2})[.](\d{4})\s*по\s*"
    r"(\d{1,2})[.](\d{1,2})[.](\d{4})",
    re.IGNORECASE,
)
_SEASON_RE = re.compile(r"(лето|зима)\s*(\d{4})", re.IGNORECASE)
_HEADER_RE = re.compile(r"(рейс|trip)", re.IGNORECASE)
_HEADER_NUMBER_RE = re.compile(r"(?:рейс|trip)\s*№?\s*(\d+)", re.IGNORECASE)

_PLACEHOLDERS = {"", "…", "...", "-", "—", "–", "н/д", "нет"}


def parse_workbook(path: str | Path) -> ParsedWorkbook:
    """Разобрать xlsx-файл в набор рейсов.

    Ошибки и предупреждения не прерывают разбор: они возвращаются в
    :class:`ParsedWorkbook`, чтобы вызывающий код мог показать их все сразу.
    """

    file_path = Path(path)
    issues: list[Issue] = []
    trips: list[ParsedTrip] = []
    route_number: str | None = None
    plate: str | None = None
    season_name: str | None = None
    season_start: dt.date | None = None
    season_end: dt.date | None = None

    workbook = load_workbook(file_path, data_only=True)
    for worksheet in workbook.worksheets:
        if worksheet.sheet_state != "visible":
            issues.append(
                Issue(
                    level="warning",
                    code="hidden_sheet",
                    message=f"Лист «{worksheet.title}» скрыт и пропущен",
                    location=worksheet.title,
                )
            )
            continue
        sheet_issues, sheet_trips = _parse_sheet(worksheet, file_path)
        issues.extend(sheet_issues)
        trips.extend(sheet_trips)

        meta = _extract_metadata(worksheet)
        if route_number is None:
            route_number = meta.route_number
        elif meta.route_number is not None and meta.route_number != route_number:
            issues.append(
                Issue(
                    level="warning",
                    code="route_mismatch",
                    message=(
                        f"В листе «{worksheet.title}» маршрут {meta.route_number}, "
                        f"а в предыдущих — {route_number}"
                    ),
                    location=worksheet.title,
                )
            )
        if plate is None:
            plate = meta.plate
        if season_name is None:
            season_name = meta.season_name
        if season_start is None:
            season_start = meta.season_start
        if season_end is None:
            season_end = meta.season_end

    if route_number is None:
        route_number = _route_from_filename(file_path)
    if plate is None:
        plate = _plate_from_filename(file_path)
    if season_name is None:
        season_name, season_start, season_end = _season_from_filename(file_path)

    trips.sort(key=lambda trip: (service_minute(trip.start_time), trip.number or 0))

    if not trips:
        issues.append(
            Issue(
                level="error",
                code="no_tables",
                message="Не найдено ни одной таблицы расписания",
                location=file_path.name,
            )
        )

    return ParsedWorkbook(
        path=file_path,
        route_number=route_number,
        plate=plate,
        season_name=season_name,
        season_start=season_start,
        season_end=season_end,
        trips=tuple(trips),
        issues=tuple(issues),
    )


@dataclass(frozen=True, slots=True)
class _TimeCell:
    row: int
    col: int
    value: dt.time
    note: str | None
    raw: Any

    @property
    def coord(self) -> str:
        return f"{get_column_letter(self.col)}{self.row}"


@dataclass(frozen=True, slots=True)
class _Run:
    cells: tuple[_TimeCell, ...]

    @property
    def col(self) -> int:
        return self.cells[0].col

    @property
    def start_row(self) -> int:
        return self.cells[0].row

    @property
    def end_row(self) -> int:
        return self.cells[-1].row


class _Sheet:
    """Доступ к значениям листа с учётом объединённых ячеек."""

    def __init__(self, worksheet: Worksheet) -> None:
        self.worksheet = worksheet
        self._merged: dict[tuple[int, int], Any] = {}
        for merged in worksheet.merged_cells.ranges:
            top_left = worksheet.cell(merged.min_row, merged.min_col).value
            for row in range(merged.min_row, merged.max_row + 1):
                for col in range(merged.min_col, merged.max_col + 1):
                    self._merged[(row, col)] = top_left

    def value(self, row: int, col: int) -> Any:
        if (row, col) in self._merged:
            return self._merged[(row, col)]
        if row < 1 or col < 1:
            return None
        if row > self.worksheet.max_row or col > self.worksheet.max_column:
            return None
        return self.worksheet.cell(row, col).value


def _parse_sheet(
    worksheet: Worksheet,
    file_path: Path,
) -> tuple[list[Issue], list[ParsedTrip]]:
    sheet = _Sheet(worksheet)
    issues: list[Issue] = []
    time_cells: list[_TimeCell] = []

    for row in worksheet.iter_rows():
        for cell in row:
            value = cell.value
            if value is None:
                continue
            moment, note, error = _parse_time_value(value)
            if error is not None:
                issues.append(
                    Issue(
                        level="error",
                        code="invalid_time",
                        message=error,
                        location=f"{worksheet.title}!{cell.coordinate}",
                    )
                )
                continue
            if moment is None:
                continue
            row_number = int(cell.row or 0)
            column_number = int(cell.column or 0)
            time_cells.append(
                _TimeCell(
                    row=row_number,
                    col=column_number,
                    value=moment,
                    note=note,
                    raw=value,
                )
            )

    by_column: dict[int, list[_TimeCell]] = defaultdict(list)
    for item in time_cells:
        by_column[item.col].append(item)

    trips: list[ParsedTrip] = []
    for column_cells in by_column.values():
        column_cells.sort(key=lambda item: item.row)
        for run in _split_runs(column_cells):
            trips.extend(_parse_run(sheet, worksheet, run, issues))

    # Отдельно проверим, не осталось ли в файле «сиротских» времён без
    # остановок: это признак нераспознанного формата.
    if time_cells and not trips:
        issues.append(
            Issue(
                level="warning",
                code="no_trips",
                message=f"На листе «{worksheet.title}» найдены времена, но не найдены рейсы",
                location=worksheet.title,
            )
        )

    return issues, trips


def _split_runs(cells: list[_TimeCell]) -> list[_Run]:
    runs: list[_Run] = []
    current: list[_TimeCell] = [cells[0]]
    for item in cells[1:]:
        if item.row == current[-1].row + 1:
            current.append(item)
        else:
            runs.append(_Run(tuple(current)))
            current = [item]
    runs.append(_Run(tuple(current)))
    return runs


def _parse_run(
    sheet: _Sheet,
    worksheet: Worksheet,
    run: _Run,
    issues: list[Issue],
) -> list[ParsedTrip]:
    stop_col = _best_stop_column(sheet, run)
    _, _, header_number = _find_header(sheet, run)

    if stop_col is None:
        return _parse_departure_run(sheet, worksheet, run, issues)

    stops: list[ParsedStop] = []
    for item in run.cells:
        raw_stop = sheet.value(item.row, stop_col)
        name = _clean_stop(raw_stop)
        if name is None and item.note and _note_is_name(item.note):
            name = _clean_stop(item.note)
        if name is None:
            issues.append(
                Issue(
                    level="warning",
                    code="empty_stop",
                    message=f"Для времени {item.value.strftime('%H:%M')} не указана остановка",
                    location=f"{worksheet.title}!{item.coord}",
                )
            )
            continue
        if _looks_like_header(name):
            continue
        stops.append(ParsedStop(name=name, time=item.value, cell=item.coord))

    if len(stops) < 2:
        issues.append(
            Issue(
                level="warning",
                code="short_trip",
                message=f"Рейс содержит меньше двух остановок ({len(stops)})",
                location=f"{worksheet.title}!{run.cells[0].coord}",
            )
        )
        return []

    for previous, current in itertools.pairwise(stops):
        if service_minute(current.time) <= service_minute(previous.time):
            issues.append(
                Issue(
                    level="error",
                    code="time_order",
                    message=(
                        f"Время {current.time.strftime('%H:%M')} не позже "
                        f"{previous.time.strftime('%H:%M')} в рейсе"
                    ),
                    location=f"{worksheet.title}!{current.cell}",
                )
            )
            return []

    flags = _nearest_day_flags(sheet, run)
    location = f"{worksheet.title}!{run.cells[0].coord}:{run.cells[-1].coord}"
    return [
        ParsedTrip(
            number=header_number,
            start_time=stops[0].time,
            stops=tuple(stops),
            day_flags=flags,
            mode="trip",
            location=location,
        )
    ]


def _parse_departure_run(
    sheet: _Sheet,
    worksheet: Worksheet,
    run: _Run,
    issues: list[Issue],
) -> list[ParsedTrip]:
    station = _station_header(sheet, run)
    if station is None:
        issues.append(
            Issue(
                level="warning",
                code="no_stop_column",
                message="Не удалось определить колонку остановок",
                location=f"{worksheet.title}!{run.cells[0].coord}",
            )
        )
        return []

    flags = _nearest_day_flags(sheet, run)
    trips: list[ParsedTrip] = []
    for item in run.cells:
        trips.append(
            ParsedTrip(
                number=None,
                start_time=item.value,
                stops=(ParsedStop(name=station, time=item.value, cell=item.coord),),
                day_flags=flags,
                mode="departure",
                location=f"{worksheet.title}!{item.coord}",
            )
        )
    return trips


def _best_stop_column(sheet: _Sheet, run: _Run) -> int | None:
    time_col = run.col
    best_key: tuple[int, int, int] | None = None
    best_col: int | None = None
    for candidate in (time_col + 1, time_col - 1):
        if candidate < 1:
            continue
        score = 0
        distinct: set[str] = set()
        for item in run.cells:
            value = sheet.value(item.row, candidate)
            if _is_placeholder(value):
                continue
            if isinstance(value, (dt.time, dt.datetime)):
                continue
            if isinstance(value, str):
                moment, _, error = _parse_time_value(value)
                if moment is not None or error is not None:
                    continue
                text = _clean_stop(value)
                if text is None or _looks_like_header(text):
                    continue
                score += 1
                distinct.add(text.casefold())
        if not score:
            continue
        key = (score, len(distinct), 1 if candidate == time_col + 1 else 0)
        if best_key is None or key > best_key:
            best_key = key
            best_col = candidate
    return best_col


def _find_header(
    sheet: _Sheet,
    run: _Run,
) -> tuple[int | None, str | None, int | None]:
    for row in range(run.start_row - 1, max(0, run.start_row - 9), -1):
        for col in (run.col, run.col + 1, run.col - 1):
            value = sheet.value(row, col)
            if not isinstance(value, str):
                continue
            text = _clean_text(value)
            if not _HEADER_RE.search(text):
                continue
            number_match = _HEADER_NUMBER_RE.search(text)
            number = int(number_match.group(1)) if number_match else None
            return row, text, number
    return None, None, None


def _nearest_day_flags(sheet: _Sheet, run: _Run) -> DayFlags | None:
    columns = (run.col, run.col + 1, run.col - 1)
    for row in range(run.start_row - 1, max(0, run.start_row - 31), -1):
        for col in columns:
            value = sheet.value(row, col)
            if not isinstance(value, str):
                continue
            flags = _day_flags(value)
            if flags is not None:
                return flags
    return None


def _station_header(sheet: _Sheet, run: _Run) -> str | None:
    for row in range(run.start_row - 1, max(0, run.start_row - 9), -1):
        for col in (run.col, run.col + 1, run.col - 1):
            value = sheet.value(row, col)
            if not isinstance(value, str):
                continue
            text = _clean_text(value)
            if not text or _looks_like_header(text) or _day_flags(text) is not None:
                continue
            if _ROUTE_RE.search(text):
                continue
            moment, _, error = _parse_time_value(text)
            if moment is not None or error is not None:
                continue
            return text
    return None


def _parse_time_value(value: Any) -> tuple[dt.time | None, str | None, str | None]:
    """Разобрать значение ячейки как время.

    Возвращает ``(время, примечание, ошибка)``. Ошибка заполняется только для
    строк, похожих на время, но с недопустимыми значениями (например, 25:10).
    """

    if isinstance(value, dt.datetime):
        return value.time().replace(tzinfo=None), None, None
    if isinstance(value, dt.time):
        return value.replace(tzinfo=None), None, None
    if isinstance(value, float) and 0 <= value < 1:
        minutes = round(value * 24 * 60)
        return dt.time(minutes // 60 % 24, minutes % 60), None, None
    if not isinstance(value, str):
        return None, None, None

    text = value.strip()
    if not text or _DATE_RE.search(text):
        return None, None, None

    match = _TIME_RE.match(text)
    if match is None:
        if re.search(r"\d{1,2}\s*[:.]\s*\d{2}", text):
            return None, None, f"Не удалось разобрать время «{text}»"
        return None, None, None

    note = (match.group(5) or "").strip() or None
    if note is not None and re.search(r"\d", note):
        # «20-69-47» или телефон: это не время, а мусорная строка.
        return None, None, None

    separator = match.group(2)
    hour = int(match.group(1))
    minute = int(match.group(3))
    second = int(match.group(4)) if match.group(4) else 0
    if not (0 <= hour < 24 and 0 <= minute < 60 and 0 <= second < 60):
        if separator == "-":
            # Телефон/номер дома, а не время.
            return None, None, None
        return None, None, f"Время «{text}» вне диапазона 00:00–23:59"
    return dt.time(hour, minute, second), note, None


def _day_flags(value: str) -> DayFlags | None:
    text = value.casefold()
    labor = "будн" in text or "рабоч" in text
    saturday = "суббот" in text
    sunday = "воскрес" in text or "выходн" in text or "празднич" in text
    if not (labor or saturday or sunday):
        return None
    return DayFlags(labor=labor, saturday=saturday, sunday_holiday=sunday)


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).replace("\u00a0", " ").split())


def _clean_stop(value: Any) -> str | None:
    if _is_placeholder(value):
        return None
    if not isinstance(value, str):
        return None
    text = _clean_text(value)
    text = re.sub(r"^\d+\s*[.)]\s*", "", text)
    text = text.strip(" .,;:-")
    if not text or text.casefold() in _PLACEHOLDERS:
        return None
    return text


def _is_placeholder(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().casefold() in _PLACEHOLDERS
    return False


def _looks_like_header(value: str) -> bool:
    text = value.casefold()
    return any(
        word in text for word in ("рейс", "trip", "перерыв", "обед", "отдых", "время отправления")
    )


def _note_is_name(note: str) -> bool:
    return len(note) > 1 and bool(re.search(r"[A-Za-zА-Яа-я]", note))


@dataclass(frozen=True, slots=True)
class _Metadata:
    route_number: str | None = None
    plate: str | None = None
    season_name: str | None = None
    season_start: dt.date | None = None
    season_end: dt.date | None = None


def _extract_metadata(worksheet: Worksheet) -> _Metadata:
    sheet = _Sheet(worksheet)
    time_rows = [
        int(cell.row or 0)
        for row in worksheet.iter_rows()
        for cell in row
        if _parse_time_value(cell.value)[0] is not None
    ]
    last_row = min(time_rows) if time_rows else min(worksheet.max_row, 30)

    texts: list[str] = []
    for row in range(1, min(last_row, worksheet.max_row) + 1):
        for col in range(1, worksheet.max_column + 1):
            value = sheet.value(row, col)
            if isinstance(value, str):
                text = _clean_text(value)
                if text:
                    texts.append(text)

    route_number = None
    plate = None
    season_name = None
    season_start = None
    season_end = None
    for text in texts:
        if route_number is None:
            match = _ROUTE_RE.search(text)
            if match:
                route_number = match.group(1).upper()
        if plate is None:
            match = _PLATE_RE.search(text)
            if match:
                plate = match.group(1).upper()
        if season_start is None:
            match = _PERIOD_RE.search(text)
            if match:
                try:
                    season_start = dt.date(
                        int(match.group(3)), int(match.group(2)), int(match.group(1))
                    )
                    season_end = dt.date(
                        int(match.group(6)), int(match.group(5)), int(match.group(4))
                    )
                except ValueError:
                    season_start = None
                    season_end = None
        if season_name is None:
            match = _SEASON_RE.search(text)
            if match:
                season_name = f"{match.group(1).capitalize()} {match.group(2)}"

    if season_name is None and season_start is not None and season_end is not None:
        if 5 <= season_start.month <= 8:
            season_name = f"Лето {season_start.year}"
        else:
            season_name = f"Зима {season_start.year}/{season_end.year}"

    return _Metadata(
        route_number=route_number,
        plate=plate,
        season_name=season_name,
        season_start=season_start,
        season_end=season_end,
    )


def _route_from_filename(path: Path) -> str | None:
    match = re.search(r"маршрут\s*№?\s*([0-9]+[А-ЯA-Z]?)", path.stem, re.IGNORECASE)
    if match:
        return match.group(1).upper()
    match = re.match(r"\s*([0-9]+[А-ЯA-Z]?)[_\s-]", path.stem)
    return match.group(1).upper() if match else None


def _plate_from_filename(path: Path) -> str | None:
    match = _FILENAME_PLATE_RE.search(path.stem)
    return match.group(1).upper() if match else None


def _season_from_filename(
    path: Path,
) -> tuple[str | None, dt.date | None, dt.date | None]:
    match = _SEASON_RE.search(path.stem)
    if not match:
        return None, None, None
    season = match.group(1).capitalize()
    year = int(match.group(2))
    if season == "Лето":
        return f"{season} {year}", dt.date(year, 6, 1), dt.date(year, 8, 31)
    return f"{season} {year}", dt.date(year, 9, 1), dt.date(year + 1, 4, 30)
