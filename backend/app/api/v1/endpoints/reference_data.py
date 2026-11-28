"""Эндпоинты справочных данных транспортного портала.

Модуль реализует команды ``Api10TransportPortalController``:

* ``POST /getRegions.php`` — список регионов;
* ``POST /getStations.php`` — список остановок;
* ``POST /getTags.php`` — список тэгов.

REST-аналоги (``GET /api/v1/regions``, ``GET /api/v1/stations``,
``GET /api/v1/tags``) опубликованы только под версионированным префиксом и не
требуют передачи учётных данных контроллера.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import (
    RegionServiceDep,
    StationServiceDep,
    TagServiceDep,
    TransportPortalAuthorizerDep,
)
from app.core.enums import CommandResult
from app.schemas.region import GetRegionsRequest, RegionEntity, RegionsResponse
from app.schemas.station import (
    GetStationsRequest,
    StationEntity,
    StationsData,
    StationsResponse,
)
from app.schemas.tag import GetTagsRequest, TagEntity, TagsData, TagsResponse

router = APIRouter(tags=["Protocol: Reference data"])
rest_router = APIRouter(tags=["REST API: Reference data"])


@router.post(
    "/getRegions.php",
    response_model=RegionsResponse,
    summary="Получить список регионов",
    description=(
        "Возвращает регионы, обслуживаемые транспортным порталом.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_regions(
    request: GetRegionsRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: RegionServiceDep,
) -> RegionsResponse:
    """Выполнить команду ``getRegions.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return RegionsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    regions = await service.load()
    return RegionsResponse(r=CommandResult.OK, data=regions)


@router.post(
    "/getStations.php",
    response_model=StationsResponse,
    summary="Получить список остановок",
    description=(
        "Возвращает остановки общественного транспорта. Строка `q` ищется по "
        "названию, короткому названию, описанию и адресу с условием `contains`; "
        "поддерживается постраничная выдача.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_stations(
    request: GetStationsRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: StationServiceDep,
) -> StationsResponse:
    """Выполнить команду ``getStations.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return StationsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    stations = await service.load(request.data)
    return StationsResponse(r=CommandResult.OK, data=stations)


@router.post(
    "/getTags.php",
    response_model=TagsResponse,
    summary="Получить список тэгов",
    description=(
        "Возвращает тэги, при необходимости отфильтрованные по типу сущности "
        "`forEntityTypeId` (например, `63` — новости).\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_tags(
    request: GetTagsRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: TagServiceDep,
) -> TagsResponse:
    """Выполнить команду ``getTags.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return TagsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    tags = await service.load(request.data)
    return TagsResponse(r=CommandResult.OK, data=tags)


@rest_router.get(
    "/regions",
    response_model=list[RegionEntity],
    summary="Получить список регионов (REST)",
    description=(
        "REST-вариант команды `getRegions.php`. Возвращает регионы, "
        "обслуживаемые транспортным порталом.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список регионов.",
)
async def list_regions(service: RegionServiceDep) -> list[RegionEntity]:
    """Вернуть регионы без авторизации по протоколу."""

    return await service.load()


@rest_router.get(
    "/stations",
    response_model=list[StationEntity],
    summary="Получить список остановок (REST)",
    description=(
        "REST-вариант команды `getStations.php`. Возвращает остановки с "
        "поиском по строке `q` и постраничной выдачей.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список остановок.",
)
async def list_stations(
    service: StationServiceDep,
    q: Annotated[
        str | None,
        Query(description="Поисковая строка по названию, описанию и адресу остановки."),
    ] = None,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=1000, description="Сколько записей вернуть (не более 1000)."),
    ] = None,
) -> list[StationEntity]:
    """Вернуть остановки без авторизации по протоколу."""

    return await service.load(StationsData(q=q, skip=skip, take=take))


@rest_router.get(
    "/tags",
    response_model=list[TagEntity],
    summary="Получить список тэгов (REST)",
    description=(
        "REST-вариант команды `getTags.php`. Возвращает тэги с фильтром по типу "
        "сущности `forEntityTypeId`.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список тэгов.",
)
async def list_tags(
    service: TagServiceDep,
    for_entity_type_id: Annotated[
        int | None,
        Query(
            alias="forEntityTypeId",
            description="Тип сущности, для которого запрашиваются тэги.",
        ),
    ] = None,
) -> list[TagEntity]:
    """Вернуть тэги без авторизации по протоколу."""

    data = TagsData.model_validate({"forEntityTypeId": for_entity_type_id})
    return await service.load(data)
