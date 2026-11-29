"""Генераторы xlsx-файлов для тестов импорта расписаний."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from openpyxl import Workbook


def build_schedule(path: Path, *, invalid_time: bool = False) -> Path:
    """Собрать xlsx с мусором сверху и двумя рядами рейсов."""

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Лист1"
    sheet["A1"] = "Автобус А193АА"
    sheet["A2"] = "Маршрут №45"
    sheet["A3"] = "Водитель Иванов И.И."
    sheet["A4"] = "телефон диспетчерской 20-69-47"
    sheet["A5"] = "расписание на будние дни"
    sheet.merge_cells("A5:H5")
    sheet["A6"] = "какой-то мусор сверху"

    pairs = (("A", "B"), ("C", "D"), ("E", "F"), ("G", "H"))
    headers = ("Рейс №1", "Рейс №2", "Перерыв", "Рейс №3")
    for (time_col, stop_col), header in zip(pairs, headers, strict=True):
        sheet[f"{time_col}10"] = header
        sheet.merge_cells(f"{time_col}10:{stop_col}10")

    times = [dt.time(5, 50), "06:10", "6:20*"]
    for index, (time_value, moment) in enumerate(
        zip(("A", "C", "G"), times, strict=True),
        1,
    ):
        stop_col = {"A": "B", "C": "D", "G": "H"}[time_value]
        for row_offset, stop in enumerate(("Остановка 1", "Остановка 2", "Остановка 3")):
            value = moment if row_offset == 0 else _shift(moment, row_offset * 10)
            if invalid_time and index == 1 and row_offset == 1:
                value = "25:10"
            sheet[f"{time_value}{11 + row_offset}"] = value
            sheet[f"{stop_col}{11 + row_offset}"] = stop

    bottom_headers = ("Рейс №4", "Рейс №5", "Рейс №6")
    for (time_col, stop_col), header in zip(pairs[:3], bottom_headers, strict=True):
        sheet[f"{time_col}14"] = header
        sheet.merge_cells(f"{time_col}14:{stop_col}14")
    for column_index, (time_col, stop_col) in enumerate((("A", "B"), ("C", "D"), ("G", "H"))):
        start_minutes = 6 * 60 + 30 + column_index * 10
        for row_offset, stop in enumerate(("Остановка 1", "Остановка 2", "Остановка 3")):
            total = start_minutes + row_offset * 10
            sheet[f"{time_col}{15 + row_offset}"] = dt.time(total // 60, total % 60)
            sheet[f"{stop_col}{15 + row_offset}"] = stop

    workbook.save(path)
    return path


def _shift(value: dt.time | str, minutes: int) -> dt.time:
    if isinstance(value, str):
        hour, minute = value.replace("*", "").split(":")
        base = dt.time(int(hour), int(minute))
    else:
        base = value
    total = base.hour * 60 + base.minute + minutes
    return dt.time(total // 60 % 24, total % 60)


def build_night_schedule(path: Path) -> Path:
    """Собрать xlsx с рейсом через полночь."""

    workbook = Workbook()
    sheet = workbook.active
    sheet["A1"] = "Автобус А193АА"
    sheet["A2"] = "Маршрут №45"
    sheet["A3"] = "Рейс №1"
    sheet.merge_cells("A3:B3")
    sheet["A4"] = "23:50"
    sheet["B4"] = "Остановка 1"
    sheet["A5"] = "00:10"
    sheet["B5"] = "Остановка 2"
    workbook.save(path)
    return path


def build_schedule_with_stops(
    path: Path,
    stops: list[str],
    *,
    start: dt.time = dt.time(8, 0),
) -> Path:
    """Собрать xlsx с одним рейсом и произвольными названиями остановок."""

    workbook = Workbook()
    sheet = workbook.active
    sheet["A1"] = "Автобус А193АА"
    sheet["A2"] = "Маршрут №45"
    sheet["A3"] = "Рейс №1"
    sheet.merge_cells("A3:B3")
    for index, stop in enumerate(stops):
        total = start.hour * 60 + start.minute + index * 10
        sheet[f"A{4 + index}"] = dt.time(total // 60 % 24, total % 60)
        sheet[f"B{4 + index}"] = stop
    workbook.save(path)
    return path
