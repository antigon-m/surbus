"""Правила эксплуатационного времени эталонных расписаний."""

from __future__ import annotations

import datetime as dt

DAY_START_MINUTE = 3 * 60


def service_minute(value: dt.time) -> int:
    """Минута от начала эксплуатационного дня (03:00).

    Времена 00:00–02:59 относятся к позднему вечеру предыдущего дня, поэтому
    при сортировке они оказываются после 23:59.
    """

    return (value.hour * 60 + value.minute - DAY_START_MINUTE) % (24 * 60)
