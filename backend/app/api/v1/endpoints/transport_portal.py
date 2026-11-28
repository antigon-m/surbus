"""Эндпоинты контроллера транспортного портала.

Модуль реализует команды ``Api10TransportPortalController``:

* ``POST /getVehicleForecasts.php`` — прогнозы по транспортному средству;
* ``POST /getStationForecasts.php`` — прогнозы по остановке;
* ``POST /getStationSchedules.php`` — расписания для остановки.

Те же команды доступны под ``settings.API_V1_PREFIX``. REST-ресурсы
(``GET /api/v1/vehicle-forecasts``, ``GET /api/v1/station-forecasts``,
``GET /api/v1/station-schedules``) опубликованы только под версионированным
префиксом и не требуют передачи учётных данных контроллера.
"""

import datetime
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import (
    StationForecastServiceDep,
    StationScheduleServiceDep,
    TransportPortalAuthorizerDep,
    VehicleForecastServiceDep,
)
from app.core.enums import CommandResult
from app.schemas.station_forecast import (
    StationForecastEntity,
    StationForecastsData,
    StationForecastsRequest,
    StationForecastsResponse,
)
from app.schemas.station_schedule import (
    StationScheduleEntity,
    StationSchedulesData,
    StationSchedulesRequest,
    StationSchedulesResponse,
)
from app.schemas.vehicle_forecast import (
    VehicleForecastEntity,
    VehicleForecastsData,
    VehicleForecastsRequest,
    VehicleForecastsResponse,
)

router = APIRouter(tags=["Transport portal"])
rest_router = APIRouter(tags=["Transport portal"])


@router.post(
    "/getVehicleForecasts.php",
    response_model=VehicleForecastsResponse,
    summary="Получить прогнозы по транспортному средству",
    description=(
        "Возвращает прогнозы прибытия транспортного средства к остановкам. "
        "Прогнозы упорядочены по времени прибытия.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_vehicle_forecasts(
    request: VehicleForecastsRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: VehicleForecastServiceDep,
) -> VehicleForecastsResponse:
    """Выполнить команду ``getVehicleForecasts.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return VehicleForecastsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    forecasts = await service.load(request.data)
    return VehicleForecastsResponse(r=CommandResult.OK, data=forecasts)


@router.post(
    "/getStationForecasts.php",
    response_model=StationForecastsResponse,
    summary="Получить прогнозы по остановке",
    description=(
        "Возвращает прогнозы прибытия транспортных средств к остановке. "
        "Прогнозы упорядочены по времени прибытия.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_station_forecasts(
    request: StationForecastsRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: StationForecastServiceDep,
) -> StationForecastsResponse:
    """Выполнить команду ``getStationForecasts.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return StationForecastsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    forecasts = await service.load(request.data)
    return StationForecastsResponse(r=CommandResult.OK, data=forecasts)


@router.post(
    "/getStationSchedules.php",
    response_model=StationSchedulesResponse,
    summary="Получить расписания для остановки",
    description=(
        "Возвращает расписание остановки для указанного маршрута и даты. "
        "Элементы упорядочены по времени.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_station_schedules(
    request: StationSchedulesRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: StationScheduleServiceDep,
) -> StationSchedulesResponse:
    """Выполнить команду ``getStationSchedules.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return StationSchedulesResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    schedules = await service.load(request.data)
    return StationSchedulesResponse(r=CommandResult.OK, data=schedules)


@rest_router.get(
    "/vehicle-forecasts",
    response_model=list[VehicleForecastEntity],
    summary="Получить прогнозы по транспортному средству (REST)",
    description=(
        "REST-вариант команды `getVehicleForecasts.php`. Возвращает прогнозы "
        "прибытия транспортного средства к остановкам.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список прогнозов, упорядоченный по времени прибытия.",
)
async def list_vehicle_forecasts(
    service: VehicleForecastServiceDep,
    device_code: Annotated[
        str | None,
        Query(
            alias="deviceCode",
            description="Код навигационного устройства. Без значения — все устройства.",
        ),
    ] = None,
) -> list[VehicleForecastEntity]:
    """Вернуть прогнозы по транспортному средству без авторизации по протоколу."""

    return await service.load(VehicleForecastsData(device_code=device_code))


@rest_router.get(
    "/station-forecasts",
    response_model=list[StationForecastEntity],
    summary="Получить прогнозы по остановке (REST)",
    description=(
        "REST-вариант команды `getStationForecasts.php`. Возвращает прогнозы "
        "прибытия транспортных средств к остановке.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список прогнозов, упорядоченный по времени прибытия.",
)
async def list_station_forecasts(
    service: StationForecastServiceDep,
    sid: Annotated[
        int | None,
        Query(description="Идентификатор остановки. Без значения — все остановки."),
    ] = None,
) -> list[StationForecastEntity]:
    """Вернуть прогнозы по остановке без авторизации по протоколу."""

    return await service.load(StationForecastsData(sid=sid))


@rest_router.get(
    "/station-schedules",
    response_model=list[StationScheduleEntity],
    summary="Получить расписания для остановки (REST)",
    description=(
        "REST-вариант команды `getStationSchedules.php`. Возвращает расписание "
        "остановки для указанного маршрута и даты.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список элементов расписания, упорядоченный по времени.",
)
async def list_station_schedules(
    service: StationScheduleServiceDep,
    sid: Annotated[int, Query(description="Идентификатор остановки.")],
    date: Annotated[
        datetime.date,
        Query(description="Дата расписания в формате ISO 8601 (YYYY-MM-DD)."),
    ],
    rid: Annotated[int, Query(description="Идентификатор маршрута.")],
) -> list[StationScheduleEntity]:
    """Вернуть расписание остановки без авторизации по протоколу."""

    return await service.load(StationSchedulesData(sid=sid, date=date, rid=rid))
