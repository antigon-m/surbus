"""Зависимости FastAPI, общие для эндпоинтов команд."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_session
from app.repositories.address_point import AddressPointRepository
from app.repositories.analytics import AnalyticsRepository
from app.repositories.auth import UserSessionRepository, WebUserRepository
from app.repositories.news import NewsRepository
from app.repositories.poll import PollRepository
from app.repositories.reference_schedule import ReferenceScheduleRepository
from app.repositories.region import RegionRepository
from app.repositories.road_event import RoadEventRepository
from app.repositories.route import RouteRepository
from app.repositories.station import StationRepository
from app.repositories.station_forecast import StationForecastRepository
from app.repositories.station_route import StationRouteRepository
from app.repositories.station_schedule import StationScheduleRepository
from app.repositories.system_window import SystemWindowRepository
from app.repositories.tag import TagRepository
from app.repositories.vehicle_animation import VehicleAnimationRepository
from app.repositories.vehicle_forecast import VehicleForecastRepository
from app.repositories.vehicle_info import VehicleInfoRepository
from app.repositories.vehicle_position import VehiclePositionRepository
from app.repositories.web_claim import WebClaimRepository, WebClaimVoteRepository
from app.services.address import AddressService
from app.services.analytics import AnalyticsService
from app.services.analytics_realtime import RealtimeForecastService
from app.services.auth import AuthService
from app.services.controller import ControllerAuthorizer
from app.services.news import NewsService
from app.services.poll import PollService
from app.services.reference_schedule import ReferenceScheduleService
from app.services.region import RegionService
from app.services.road_event import RoadEventService
from app.services.route import RouteService
from app.services.station import StationService
from app.services.station_forecast import StationForecastService
from app.services.station_route import StationRouteService
from app.services.station_schedule import StationScheduleService
from app.services.system_window import SystemWindowService
from app.services.tag import TagService
from app.services.vehicle_animation import VehicleAnimationService
from app.services.vehicle_forecast import VehicleForecastService
from app.services.vehicle_info import VehicleInfoService
from app.services.vehicle_position import VehiclePositionService
from app.services.web_claim import WebClaimService, WebClaimVoteService

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_controller_authorizer() -> ControllerAuthorizer:
    """Создать объект авторизации для контроллера из настроек."""

    return ControllerAuthorizer(settings.CONTROLLER)


def get_transport_portal_authorizer() -> ControllerAuthorizer:
    """Создать объект авторизации контроллера транспортного портала."""

    return ControllerAuthorizer(settings.TRANSPORT_PORTAL_CONTROLLER)


def get_system_window_service(session: SessionDep) -> SystemWindowService:
    """Создать сервис системных окон для текущего запроса."""

    return SystemWindowService(SystemWindowRepository(session))


def get_address_service(session: SessionDep) -> AddressService:
    """Создать сервис адресов для текущего запроса."""

    return AddressService(
        AddressPointRepository(session),
        search_radius_m=settings.ADDRESS_SEARCH_RADIUS_M,
        search_limit=settings.ADDRESS_SEARCH_LIMIT,
    )


def get_region_service(session: SessionDep) -> RegionService:
    """Создать сервис регионов для текущего запроса."""

    return RegionService(RegionRepository(session))


def get_station_service(session: SessionDep) -> StationService:
    """Создать сервис остановок для текущего запроса."""

    return StationService(StationRepository(session))


def get_tag_service(session: SessionDep) -> TagService:
    """Создать сервис тэгов для текущего запроса."""

    return TagService(TagRepository(session))


def get_news_service(session: SessionDep) -> NewsService:
    """Создать сервис новостей для текущего запроса."""

    return NewsService(NewsRepository(session))


def get_vehicle_forecast_service(session: SessionDep) -> VehicleForecastService:
    """Создать сервис прогнозов по транспортному средству."""

    return VehicleForecastService(VehicleForecastRepository(session))


def get_station_forecast_service(session: SessionDep) -> StationForecastService:
    """Создать сервис прогнозов по остановке."""

    return StationForecastService(StationForecastRepository(session))


def get_station_schedule_service(session: SessionDep) -> StationScheduleService:
    """Создать сервис расписаний остановок."""

    return StationScheduleService(StationScheduleRepository(session))


def get_route_service(session: SessionDep) -> RouteService:
    """Создать сервис маршрутов."""

    return RouteService(RouteRepository(session))


def get_station_route_service(session: SessionDep) -> StationRouteService:
    """Создать сервис маршрутов остановки."""

    return StationRouteService(StationRouteRepository(session))


def get_web_claim_vote_service(session: SessionDep) -> WebClaimVoteService:
    """Создать сервис оценки обращений пользователей."""

    return WebClaimVoteService(WebClaimVoteRepository(session))


def get_web_claim_service(session: SessionDep) -> WebClaimService:
    """Создать сервис обращений пользователей."""

    return WebClaimService(
        WebClaimRepository(session),
        WebClaimVoteRepository(session),
    )


def get_road_event_service(session: SessionDep) -> RoadEventService:
    """Создать сервис дорожных событий."""

    return RoadEventService(RoadEventRepository(session))


def get_auth_service(session: SessionDep) -> AuthService:
    """Создать сервис авторизации."""

    return AuthService(WebUserRepository(session), UserSessionRepository(session))


def get_vehicle_animation_service(session: SessionDep) -> VehicleAnimationService:
    """Создать сервис анимаций движения транспорта."""

    return VehicleAnimationService(VehicleAnimationRepository(session))


def get_vehicle_info_service(session: SessionDep) -> VehicleInfoService:
    """Создать сервис сведений о транспортном средстве."""

    return VehicleInfoService(VehicleInfoRepository(session))


def get_vehicle_position_service(session: SessionDep) -> VehiclePositionService:
    """Создать сервис истории GPS-наблюдений транспорта."""

    return VehiclePositionService(VehiclePositionRepository(session))


def get_poll_service(session: SessionDep) -> PollService:
    """Создать сервис опросов."""

    return PollService(PollRepository(session))


def get_analytics_service(session: SessionDep) -> AnalyticsService:
    """Создать сервис статистики движения по GPS-наблюдениям."""

    return AnalyticsService(AnalyticsRepository(session), settings.ANALYTICS)


def get_realtime_service(session: SessionDep) -> RealtimeForecastService:
    """Создать сервис сверки прогнозов прибытия с расписанием."""

    return RealtimeForecastService(
        StationForecastRepository(session),
        AnalyticsRepository(session),
        settings.ANALYTICS,
    )


def get_reference_schedule_service(
    session: SessionDep,
) -> ReferenceScheduleService:
    """Создать сервис редактирования эталонных расписаний."""

    return ReferenceScheduleService(ReferenceScheduleRepository(session))


def get_realtime_service(session: SessionDep) -> RealtimeForecastService:
    """Создать сервис сверки прогнозов прибытия с расписанием."""

    return RealtimeForecastService(
        StationForecastRepository(session),
        AnalyticsRepository(session),
        settings.ANALYTICS,
    )


ControllerAuthorizerDep = Annotated[
    ControllerAuthorizer,
    Depends(get_controller_authorizer),
]
TransportPortalAuthorizerDep = Annotated[
    ControllerAuthorizer,
    Depends(get_transport_portal_authorizer),
]
SystemWindowServiceDep = Annotated[
    SystemWindowService,
    Depends(get_system_window_service),
]
AddressServiceDep = Annotated[
    AddressService,
    Depends(get_address_service),
]
RegionServiceDep = Annotated[
    RegionService,
    Depends(get_region_service),
]
StationServiceDep = Annotated[
    StationService,
    Depends(get_station_service),
]
TagServiceDep = Annotated[
    TagService,
    Depends(get_tag_service),
]
NewsServiceDep = Annotated[
    NewsService,
    Depends(get_news_service),
]
VehicleForecastServiceDep = Annotated[
    VehicleForecastService,
    Depends(get_vehicle_forecast_service),
]
StationForecastServiceDep = Annotated[
    StationForecastService,
    Depends(get_station_forecast_service),
]
StationScheduleServiceDep = Annotated[
    StationScheduleService,
    Depends(get_station_schedule_service),
]
RouteServiceDep = Annotated[
    RouteService,
    Depends(get_route_service),
]
StationRouteServiceDep = Annotated[
    StationRouteService,
    Depends(get_station_route_service),
]
WebClaimVoteServiceDep = Annotated[
    WebClaimVoteService,
    Depends(get_web_claim_vote_service),
]
WebClaimServiceDep = Annotated[
    WebClaimService,
    Depends(get_web_claim_service),
]
RoadEventServiceDep = Annotated[
    RoadEventService,
    Depends(get_road_event_service),
]
AuthServiceDep = Annotated[
    AuthService,
    Depends(get_auth_service),
]
VehicleAnimationServiceDep = Annotated[
    VehicleAnimationService,
    Depends(get_vehicle_animation_service),
]
VehicleInfoServiceDep = Annotated[
    VehicleInfoService,
    Depends(get_vehicle_info_service),
]
VehiclePositionServiceDep = Annotated[
    VehiclePositionService,
    Depends(get_vehicle_position_service),
]
PollServiceDep = Annotated[
    PollService,
    Depends(get_poll_service),
]
AnalyticsServiceDep = Annotated[
    AnalyticsService,
    Depends(get_analytics_service),
]
RealtimeServiceDep = Annotated[
    RealtimeForecastService,
    Depends(get_realtime_service),
]
ReferenceScheduleServiceDep = Annotated[
    ReferenceScheduleService,
    Depends(get_reference_schedule_service),
]
RealtimeServiceDep = Annotated[
    RealtimeForecastService,
    Depends(get_realtime_service),
]
