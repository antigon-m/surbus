"""Эндпоинты дорожных событий.

Модуль реализует команды ``Api10CommonController``:

* ``POST /addRoadEvent.php`` — добавление дорожного события;
* ``POST /getRoadEvents.php`` — список дорожных событий;
* ``POST /getRoadEventTypes.php`` — справочник типов событий.

REST-аналоги (``GET /api/v1/road-events``, ``GET /api/v1/road-event-types``,
``POST /api/v1/road-events``) опубликованы только под версионированным
префиксом и не требуют передачи учётных данных контроллера.
"""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import ControllerAuthorizerDep, RoadEventServiceDep
from app.core.enums import CommandResult
from app.schemas.road_event import (
    AddRoadEventRequest,
    AddRoadEventResponse,
    GetRoadEventsRequest,
    GetRoadEventTypesRequest,
    RestRoadEventRequest,
    RoadEventEntity,
    RoadEventsData,
    RoadEventsResponse,
    RoadEventTypeEntity,
    RoadEventTypesData,
    RoadEventTypesResponse,
)

router = APIRouter(tags=["Protocol: Road events"])
rest_router = APIRouter(tags=["REST API: Road events"])


@router.post(
    "/addRoadEvent.php",
    response_model=AddRoadEventResponse,
    summary="Добавить дорожное событие",
    description=(
        "Создаёт дорожное событие с заголовком, типом, координатами и "
        "идентификатором пользователя.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с идентификатором созданного события.",
)
async def add_road_event(
    request: AddRoadEventRequest,
    authorizer: ControllerAuthorizerDep,
    service: RoadEventServiceDep,
) -> AddRoadEventResponse:
    """Выполнить команду ``addRoadEvent.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return AddRoadEventResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    event_id = await service.create(request.data)
    return AddRoadEventResponse(r=CommandResult.OK, data=event_id)


@router.post(
    "/getRoadEvents.php",
    response_model=RoadEventsResponse,
    summary="Получить список дорожных событий",
    description=(
        "Возвращает дорожные события с вложенными типом и статусом, "
        "упорядоченные по времени создания.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со списком дорожных событий.",
)
async def get_road_events(
    request: GetRoadEventsRequest,
    authorizer: ControllerAuthorizerDep,
    service: RoadEventServiceDep,
) -> RoadEventsResponse:
    """Выполнить команду ``getRoadEvents.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return RoadEventsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    events = await service.load(request.data)
    return RoadEventsResponse(r=CommandResult.OK, data=events)


@router.post(
    "/getRoadEventTypes.php",
    response_model=RoadEventTypesResponse,
    summary="Получить типы дорожных событий",
    description=(
        "Возвращает справочник типов дорожных событий с иконками.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со справочником типов событий.",
)
async def get_road_event_types(
    request: GetRoadEventTypesRequest,
    authorizer: ControllerAuthorizerDep,
    service: RoadEventServiceDep,
) -> RoadEventTypesResponse:
    """Выполнить команду ``getRoadEventTypes.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return RoadEventTypesResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    types = await service.load_types(request.data)
    return RoadEventTypesResponse(r=CommandResult.OK, data=types)


@rest_router.get(
    "/road-events",
    response_model=list[RoadEventEntity],
    summary="Получить список дорожных событий (REST)",
    description=(
        "REST-вариант команды `getRoadEvents.php`. Возвращает дорожные события "
        "с типами и статусами.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список дорожных событий.",
)
async def list_road_events(service: RoadEventServiceDep) -> list[RoadEventEntity]:
    """Вернуть дорожные события без авторизации по протоколу."""

    return await service.load(RoadEventsData())


@rest_router.post(
    "/road-events",
    response_model=RoadEventEntity,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить дорожное событие (REST)",
    description=(
        "REST-вариант команды `addRoadEvent.php`. Создаёт дорожное событие и "
        "возвращает созданную запись вместе с типом и статусом.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Созданное дорожное событие.",
)
async def create_road_event(
    service: RoadEventServiceDep,
    request: RestRoadEventRequest,
) -> RoadEventEntity:
    """Создать дорожное событие без авторизации по протоколу."""

    event_id = await service.create(request)
    event = await service.get(event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Событие не найдено.",
        )
    return event


@rest_router.get(
    "/road-event-types",
    response_model=list[RoadEventTypeEntity],
    summary="Получить типы дорожных событий (REST)",
    description=(
        "REST-вариант команды `getRoadEventTypes.php`. Возвращает справочник "
        "типов дорожных событий.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Справочник типов событий.",
)
async def list_road_event_types(service: RoadEventServiceDep) -> list[RoadEventTypeEntity]:
    """Вернуть типы дорожных событий без авторизации по протоколу."""

    return await service.load_types(RoadEventTypesData())
