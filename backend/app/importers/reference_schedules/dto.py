"""Структуры данных импорта эталонных расписаний."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from app.core.schedule_time import service_minute

IssueLevel = Literal["warning", "error"]
TripMode = Literal["trip", "departure"]

__all__ = [
    "DayFlags",
    "Issue",
    "ParsedStop",
    "ParsedTrip",
    "ParsedWorkbook",
    "parse_day_flags",
    "service_minute",
]


@dataclass(frozen=True, slots=True)
class DayFlags:
    """Признаки дней, к которым относится расписание."""

    labor: bool = False
    saturday: bool = False
    sunday_holiday: bool = False

    def any(self) -> bool:
        """Вернуть ``True``, если выбран хотя бы один тип дня."""

        return self.labor or self.saturday or self.sunday_holiday


def parse_day_flags(value: str) -> DayFlags:
    """Разобрать список типов дней ``labor,saturday,sunday``."""

    tokens = {token.strip().casefold() for token in value.split(",") if token.strip()}
    labor = bool(tokens & {"labor", "labour", "будни", "рабочие", "weekday", "weekdays"})
    saturday = bool(tokens & {"saturday", "saturdays", "суббота", "субботы"})
    sunday = bool(
        tokens
        & {
            "sunday",
            "sundays",
            "sunday_holiday",
            "holiday",
            "holidays",
            "воскресенье",
            "выходные",
            "праздники",
        }
    )
    if not (labor or saturday or sunday):
        labor = True
    return DayFlags(labor=labor, saturday=saturday, sunday_holiday=sunday)


@dataclass(frozen=True, slots=True)
class Issue:
    """Предупреждение или ошибка разбора."""

    level: IssueLevel
    code: str
    message: str
    location: str | None = None


@dataclass(frozen=True, slots=True)
class ParsedStop:
    """Остановка рейса с плановым временем."""

    name: str
    time: dt.time
    cell: str | None = None


@dataclass(frozen=True, slots=True)
class ParsedTrip:
    """Разобранный рейс."""

    number: int | None
    start_time: dt.time
    stops: tuple[ParsedStop, ...]
    day_flags: DayFlags | None = None
    mode: TripMode = "trip"
    issues: tuple[Issue, ...] = field(default_factory=tuple)
    location: str | None = None


@dataclass(frozen=True, slots=True)
class ParsedWorkbook:
    """Результат разбора одного xlsx-файла."""

    path: Path
    route_number: str | None
    plate: str | None
    season_name: str | None
    season_start: dt.date | None
    season_end: dt.date | None
    trips: tuple[ParsedTrip, ...]
    issues: tuple[Issue, ...] = field(default_factory=tuple)

    @property
    def errors(self) -> tuple[Issue, ...]:
        """Только ошибки."""

        return tuple(issue for issue in self.issues if issue.level == "error")

    @property
    def warnings(self) -> tuple[Issue, ...]:
        """Только предупреждения."""

        return tuple(issue for issue in self.issues if issue.level == "warning")
