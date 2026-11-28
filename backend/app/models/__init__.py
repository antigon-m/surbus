"""ORM-модели.

Импорт пакета регистрирует все модели в ``Base.metadata``; это необходимо
для автогенерации Alembic и для ``create_all`` в тестах.
"""

from app.models.address_point import AddressPoint
from app.models.route import Route, RoutePoint, RouteStation, RouteSubroute, StationRoute
from app.models.station_forecast import StationForecast
from app.models.station_schedule import StationSchedule
from app.models.system_window import SystemWindow
from app.models.vehicle_forecast import VehicleForecast
from app.models.web_claim import WebClaimVote

__all__ = [
    "AddressPoint",
    "Route",
    "RoutePoint",
    "RouteStation",
    "RouteSubroute",
    "StationForecast",
    "StationRoute",
    "StationSchedule",
    "SystemWindow",
    "VehicleForecast",
    "WebClaimVote",
]
