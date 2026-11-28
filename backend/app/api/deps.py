"""Зависимости FastAPI, общие для эндпоинтов команд."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_session
from app.repositories.address_point import AddressPointRepository
from app.repositories.route import RouteRepository
from app.repositories.station_forecast import StationForecastRepository
from app.repositories.station_route import StationRouteRepository
from app.repositories.station_schedule import StationScheduleRepository
from app.repositories.system_window import SystemWindowRepository
from app.repositories.vehicle_forecast import VehicleForecastRepository
from app.repositories.web_claim import WebClaimVoteRepository
from app.services.address import AddressService
from app.services.controller import ControllerAuthorizer
from app.services.route import RouteService
from app.services.station_forecast import StationForecastService
from app.services.station_route import StationRouteService
from app.services.station_schedule import StationScheduleService
from app.services.system_window import SystemWindowService
from app.services.vehicle_forecast import VehicleForecastService
from app.services.web_claim import WebClaimVoteService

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
