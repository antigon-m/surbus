"""Runtime-модель прогноза прибытия к остановке.

Не ORM: данные приходят из внешнего портала и живут только в памяти запроса.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class StationForecast:
    """Прогноз прибытия транспортного средства к остановке.

    Запись возвращается командой ``getStationForecasts.php``.
    """

    station_id: int
    device_code: str
    route_id: int
    route_short_name: str
    route_name: str
    route_number: str
    route_type_id: int
    subroute_id: int
    last_station: str
    where_go: str
    arrival_time_in_sec: int
    type_id: int
    vehicle_tag_ids: list[int] = field(default_factory=list)
