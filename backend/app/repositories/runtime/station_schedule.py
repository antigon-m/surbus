"""Runtime-модель элемента расписания остановки.

Не ORM: данные приходят из внешнего портала и живут только в памяти запроса.
"""

import datetime
from dataclasses import dataclass


@dataclass(slots=True)
class StationSchedule:
    """Элемент расписания остановки для маршрута и даты.

    Запись возвращается командой ``getStationSchedules.php``.
    """

    id: int
    schedule_element_id: int
    station_id: int
    route_id: int
    date: datetime.date
    time: str
    ord: int
