"""ORM-модели.

Импорт пакета регистрирует все модели в ``Base.metadata``; это необходимо
для автогенерации Alembic и для ``create_all`` в тестах.
"""

from app.db.models.address_point import AddressPoint
from app.db.models.auth import WebUser, WebUserSession
from app.db.models.news import News, news_tags
from app.db.models.poll import Poll, PollAnswer, PollOption, PollQuestion
from app.db.models.reference_schedule import (
    DayType,
    ReferenceSchedule,
    ScheduleVariant,
    Season,
    Trip,
    TripVariant,
)
from app.db.models.region import Region
from app.db.models.road_event import RoadEvent, RoadEventStatus, RoadEventType
from app.db.models.route import Route, RoutePoint, RouteStation, RouteSubroute, StationRoute
from app.db.models.station import Station
from app.db.models.station_forecast import StationForecast
from app.db.models.station_schedule import StationSchedule, StationSchedulesFull
from app.db.models.system_window import SystemWindow
from app.db.models.tag import Tag
from app.db.models.vehicle_animation import VehicleAnimation
from app.db.models.vehicle_forecast import VehicleForecast
from app.db.models.vehicle_position import VehiclePosition
from app.db.models.web_claim import (
    WebClaim,
    WebClaimImage,
    WebClaimStatus,
    WebClaimType,
    WebClaimVote,
)

__all__ = [
    "AddressPoint",
    "DayType",
    "News",
    "Poll",
    "PollAnswer",
    "PollOption",
    "PollQuestion",
    "ReferenceSchedule",
    "Region",
    "RoadEvent",
    "RoadEventStatus",
    "RoadEventType",
    "Route",
    "RoutePoint",
    "RouteStation",
    "RouteSubroute",
    "ScheduleVariant",
    "Season",
    "Station",
    "StationForecast",
    "StationRoute",
    "StationSchedule",
    "StationSchedulesFull",
    "SystemWindow",
    "Tag",
    "Trip",
    "TripVariant",
    "VehicleAnimation",
    "VehicleForecast",
    "VehiclePosition",
    "WebClaim",
    "WebClaimImage",
    "WebClaimStatus",
    "WebClaimType",
    "WebClaimVote",
    "WebUser",
    "WebUserSession",
    "news_tags",
]
