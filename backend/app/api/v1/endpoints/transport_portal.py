"""Эндпоинты контроллера транспортного портала.

Модуль реализует команды ``Api10TransportPortalController``:

* ``POST /getVehicleForecasts.php`` — прогнозы по транспортному средству;
* ``POST /getStationForecasts.php`` — прогнозы по остановке;
* ``POST /getStationSchedules.php`` — расписания для остановки;
* ``POST /getRoutes.php`` — список маршрутов;
* ``POST /getStationRoutes.php`` — маршруты остановки;
* ``POST /getRouteById.php`` — подробное описание маршрута.

Те же команды доступны под ``settings.API_V1_PREFIX``. REST-ресурсы
(``GET /api/v1/vehicle-forecasts``, ``GET /api/v1/station-forecasts``,
``GET /api/v1/station-schedules``, ``GET /api/v1/routes``,
``GET /api/v1/routes/geometry``, ``GET /api/v1/routes/{route_id}``,
``GET /api/v1/station-routes``)
опубликованы только под версионированным префиксом и не требуют передачи
учётных данных контроллера.
"""

import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from app.api.deps import (
    RouteServiceDep,
    StationForecastServiceDep,
    StationRouteServiceDep,
    StationScheduleServiceDep,
    TransportPortalAuthorizerDep,
    VehicleForecastServiceDep,
)
from app.core.enums import CommandResult
from app.schemas.route import (
    RouteByIdData,
    RouteByIdEntity,
    RouteByIdRequest,
    RouteByIdResponse,
    RouteEntity,
    RoutesData,
    RouteSortCondition,
    RouteSortDirection,
    RouteSortField,
    RoutesRequest,
    RoutesResponse,
)
from app.schemas.station_forecast import (
    StationForecastEntity,
    StationForecastsData,
    StationForecastsRequest,
    StationForecastsResponse,
)
from app.schemas.station_route import (
    StationRouteEntity,
    StationRoutesData,
    StationRoutesRequest,
    StationRoutesResponse,
)
from app.schemas.station_schedule import (
    GetStationSchedulesFullRequest,
    StationScheduleEntity,
    StationSchedulesData,
    StationSchedulesFullData,
    StationSchedulesFullEntity,
    StationSchedulesFullResponse,
    StationSchedulesRequest,
    StationSchedulesResponse,
)
from app.schemas.vehicle_forecast import (
    VehicleForecastEntity,
    VehicleForecastsData,
    VehicleForecastsRequest,
    VehicleForecastsResponse,
)

router = APIRouter(tags=["Protocol: Transport portal"])
rest_router = APIRouter(tags=["REST API: Transport portal"])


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

    return await service.load(VehicleForecastsData.model_validate({"deviceCode": device_code}))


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


@router.post(
    "/getRoutes.php",
    response_model=RoutesResponse,
    summary="Получить список маршрутов",
    description=(
        "Возвращает список маршрутов. Строка `q` ищется по названию, короткому "
        "названию, начальной и конечной остановкам с условием `contains`. "
        "Поддерживаются сортировка и постраничная выдача.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_routes(
    request: RoutesRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: RouteServiceDep,
) -> RoutesResponse:
    """Выполнить команду ``getRoutes.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return RoutesResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    routes = await service.load(request.data)
    return RoutesResponse(r=CommandResult.OK, data=routes)


@router.post(
    "/getStationRoutes.php",
    response_model=StationRoutesResponse,
    summary="Получить список маршрутов для остановки",
    description=(
        "Возвращает маршруты, проходящие через остановку `sid`.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_station_routes(
    request: StationRoutesRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: StationRouteServiceDep,
) -> StationRoutesResponse:
    """Выполнить команду ``getStationRoutes.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return StationRoutesResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    routes = await service.load(request.data)
    return StationRoutesResponse(r=CommandResult.OK, data=routes)


@router.post(
    "/getRouteById.php",
    response_model=RouteByIdResponse,
    summary="Получить маршрут",
    description=(
        "Возвращает подробное описание маршрута с подмаршрутами, точками и "
        "остановками. Поле `id` необязательно: без него возвращаются все "
        "маршруты.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_route_by_id(
    request: RouteByIdRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: RouteServiceDep,
) -> RouteByIdResponse:
    """Выполнить команду ``getRouteById.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return RouteByIdResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    routes = await service.load_by_id(request.data)
    return RouteByIdResponse(r=CommandResult.OK, data=routes)


@rest_router.get(
    "/routes",
    response_model=list[RouteEntity],
    summary="Получить список маршрутов (REST)",
    description=(
        "REST-вариант команды `getRoutes.php`. Возвращает список маршрутов с "
        "поиском по строке `q` и сортировкой.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список маршрутов.",
)
async def list_routes(
    service: RouteServiceDep,
    q: Annotated[
        str | None,
        Query(description="Поисковая строка по названию и остановкам."),
    ] = None,
    sort: Annotated[
        RouteSortField | None,
        Query(description="Поле сортировки."),
    ] = None,
    order: Annotated[
        RouteSortDirection,
        Query(description="Направление сортировки: `asc` или `desc`."),
    ] = RouteSortDirection.ASC,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=1000, description="Сколько записей вернуть (не более 1000)."),
    ] = None,
) -> list[RouteEntity]:
    """Вернуть список маршрутов без авторизации по протоколу."""

    sort_conditions: list[RouteSortCondition] = []
    if sort is not None:
        sort_conditions.append(
            RouteSortCondition.model_validate(
                {
                    "fieldName": sort,
                    "isDesc": order is RouteSortDirection.DESC,
                }
            )
        )

    return await service.load(RoutesData(q=q, sort=sort_conditions, skip=skip, take=take))


@rest_router.get(
    "/routes/geometry",
    response_model=list[RouteByIdEntity],
    summary="Получить геометрию всех маршрутов (REST)",
    description=(
        "Возвращает все маршруты сразу с подмаршрутами, точками и остановками "
        "одним ответом. Это пакетный вариант ``GET /api/v1/routes/{route_id}``: "
        "он избавляет клиента от десятков последовательных запросов при "
        "построении схемы движения и расчёте статистики.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Все маршруты с геометрией.",
)
async def list_routes_geometry(service: RouteServiceDep) -> list[RouteByIdEntity]:
    """Вернуть геометрию всех маршрутов без авторизации по протоколу."""

    return await service.load_geometry()


@rest_router.get(
    "/routes/{route_id}",
    response_model=RouteByIdEntity,
    summary="Получить маршрут (REST)",
    description=(
        "REST-вариант команды `getRouteById.php`. Возвращает подробное описание "
        "маршрута с подмаршрутами, точками и остановками.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Подробное описание маршрута.",
    responses={404: {"description": "Маршрут не найден."}},
)
async def get_route_by_id_rest(
    service: RouteServiceDep,
    route_id: Annotated[int, Path(description="Идентификатор маршрута.")],
) -> RouteByIdEntity:
    """Вернуть маршрут без авторизации по протоколу."""

    routes = await service.load_by_id(RouteByIdData(id=route_id))
    if not routes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Маршрут не найден.",
        )
    return routes[0]


@rest_router.get(
    "/station-routes",
    response_model=list[StationRouteEntity],
    summary="Получить список маршрутов для остановки (REST)",
    description=(
        "REST-вариант команды `getStationRoutes.php`. Возвращает маршруты, "
        "проходящие через остановку.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список маршрутов остановки.",
)
async def list_station_routes(
    service: StationRouteServiceDep,
    sid: Annotated[int, Query(description="Идентификатор остановки.")],
) -> list[StationRouteEntity]:
    """Вернуть маршруты остановки без авторизации по протоколу."""

    return await service.load(StationRoutesData(sid=sid))


@router.post(
    "/getStationSchedulesFull.php",
    response_model=StationSchedulesFullResponse,
    summary="Получить полное расписание остановки",
    description=(
        "Возвращает полное расписание остановки для маршрута: точки отправления "
        "(`byTrips`) или интервалы движения (`byIntervals`). Состав элементов "
        "`points` и `intervals` в спецификации не описан и передаётся без "
        "преобразования.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с полным расписанием остановки.",
)
async def get_station_schedules_full(
    request: GetStationSchedulesFullRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: StationScheduleServiceDep,
) -> StationSchedulesFullResponse:
    """Выполнить команду ``getStationSchedulesFull.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return StationSchedulesFullResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    schedule = await service.load_full(request.data)
    return StationSchedulesFullResponse(r=CommandResult.OK, data=schedule)


@rest_router.get(
    "/station-schedules/full",
    response_model=StationSchedulesFullEntity,
    summary="Получить полное расписание остановки (REST)",
    description=(
        "REST-вариант команды `getStationSchedulesFull.php`. Возвращает полное "
        "расписание остановки для маршрута.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Полное расписание остановки.",
)
async def get_station_schedules_full_rest(
    service: StationScheduleServiceDep,
    sid: Annotated[int, Query(description="Идентификатор остановки.")],
    rtype: Annotated[str, Query(min_length=1, description="Тип маршрута.")],
    rnum: Annotated[str, Query(min_length=1, description="Номер маршрута.")],
    date: Annotated[
        datetime.date | None,
        Query(description="Дата расписания в формате ISO 8601 (YYYY-MM-DD)."),
    ] = None,
    rid: Annotated[
        int | None,
        Query(description="Идентификатор маршрута."),
    ] = None,
) -> StationSchedulesFullEntity:
    """Вернуть полное расписание остановки без авторизации по протоколу."""

    data = StationSchedulesFullData(sid=sid, rtype=rtype, rnum=rnum, date=date, rid=rid)
    return await service.load_full(data)
