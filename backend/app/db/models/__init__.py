"""ORM-модели приложения.

Импорт пакета регистрирует все модели в ``Base.metadata``; это необходимо
для автогенерации Alembic и для ``create_all`` в тестах.
"""

from app.db.models.address_point import AddressPoint
from app.db.models.day_type import DayType
from app.db.models.reference_schedule import ReferenceSchedule
from app.db.models.route import Route, RoutePoint, RouteStation, RouteSubroute
from app.db.models.station import Station
from app.db.models.system_window import SystemWindow
from app.db.models.trip import Trip
from app.db.models.trip_variant import TripVariant
from app.db.models.vehicle_forecast import VehicleForecast
from app.db.models.web_claim import WebClaimVote

__all__ = [
    "AddressPoint",
    "DayType",
    "ReferenceSchedule",
    "Route",
    "RoutePoint",
    "RouteStation",
    "RouteSubroute",
    "Station",
    "SystemWindow",
    "Trip",
    "TripVariant",
    "VehicleForecast",
    "WebClaimVote",
]
