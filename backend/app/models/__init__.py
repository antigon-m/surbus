"""ORM-модели.

Импорт пакета регистрирует все модели в ``Base.metadata``; это необходимо
для автогенерации Alembic и для ``create_all`` в тестах.
"""

from app.models.address_point import AddressPoint
from app.models.auth import WebUser, WebUserSession
from app.models.news import News, news_tags
from app.models.poll import Poll, PollAnswer, PollOption, PollQuestion
from app.models.region import Region
from app.models.road_event import RoadEvent, RoadEventStatus, RoadEventType
from app.models.route import Route, RoutePoint, RouteStation, RouteSubroute, StationRoute
from app.models.station import Station
from app.models.station_forecast import StationForecast
from app.models.station_schedule import StationSchedule, StationSchedulesFull
from app.models.system_window import SystemWindow
from app.models.tag import Tag
from app.models.vehicle_animation import VehicleAnimation
from app.models.vehicle_forecast import VehicleForecast
from app.models.web_claim import (
    WebClaim,
    WebClaimImage,
    WebClaimStatus,
    WebClaimType,
    WebClaimVote,
)

__all__ = [
    "AddressPoint",
    "News",
    "Poll",
    "PollAnswer",
    "PollOption",
    "PollQuestion",
    "Region",
    "RoadEvent",
    "RoadEventStatus",
    "RoadEventType",
    "Route",
    "RoutePoint",
    "RouteStation",
    "RouteSubroute",
    "Station",
    "StationForecast",
    "StationRoute",
    "StationSchedule",
    "StationSchedulesFull",
    "SystemWindow",
    "Tag",
    "VehicleAnimation",
    "VehicleForecast",
    "WebClaim",
    "WebClaimImage",
    "WebClaimStatus",
    "WebClaimType",
    "WebClaimVote",
    "WebUser",
    "WebUserSession",
    "news_tags",
]
