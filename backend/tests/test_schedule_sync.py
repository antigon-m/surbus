"""Тесты разбора расписаний транспортного портала.

Сеть не используется: проверяется только преобразование ответа
``getStationSchedulesFull.php`` в отправления и выбор опорных дат.
"""

import datetime as dt

from app.services.schedule_sync import (
    _parse_time,
    parse_departures,
    representative_dates,
)


def test_parse_departures_groups_by_element() -> None:
    payload = {
        "type": "byTrips",
        "points": [
            {"id": 1, "scheduleElementId": 10, "stationId": 5, "time": "07:30:00", "ord": 1},
            {"id": 2, "scheduleElementId": 10, "stationId": 6, "time": "07:45:00", "ord": 1},
            {"id": 3, "scheduleElementId": 11, "stationId": 5, "time": "08:00:00", "ord": 1},
        ],
        "intervals": [],
    }

    departures = parse_departures(payload)

    assert [departure.element_id for departure in departures] == [10, 11]
    first = departures[0]
    assert first.start_time == dt.datetime(2000, 1, 1, 7, 30)
    assert [station_id for station_id, _ in first.entries] == [5, 6]
    assert departures[1].start_time == dt.datetime(2000, 1, 1, 8, 0)


def test_parse_departures_skips_invalid_points() -> None:
    payload = {
        "points": [
            {"scheduleElementId": 10, "stationId": 5, "time": "bad"},
            {"scheduleElementId": None, "stationId": 5, "time": "07:30:00"},
        ]
    }

    assert parse_departures(payload) == []
    assert parse_departures(None) == []
    assert parse_departures({"points": "no"}) == []


def test_parse_time_validates_ranges() -> None:
    assert _parse_time("07:05") == dt.datetime(2000, 1, 1, 7, 5)
    assert _parse_time("25:00:00") is None
    assert _parse_time(730) is None


def test_representative_dates_pick_tuesday_and_saturday() -> None:
    # 2 ноября 2026 — понедельник.
    dates = representative_dates(dt.date(2026, 11, 2))

    assert dates == [
        (dt.date(2026, 11, 3), "weekdays"),
        (dt.date(2026, 11, 7), "weekends"),
    ]
