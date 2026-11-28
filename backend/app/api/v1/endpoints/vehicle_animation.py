"""Эндпоинт анимации движения транспорта.

``POST /getVehiclesAnimation.php`` — команда протокола
``Api10TransportPortalController`` (`ct = 26`) с проверкой токена, номера
контроллера и региона.

REST-аналог ``GET /api/v1/vehicles-animation`` опубликован только под
версионированным префиксом и не требует передачи учётных данных контроллера.
"""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import AfterValidator

from app.api.deps import TransportPortalAuthorizerDep, VehicleAnimationServiceDep
from app.core.enums import CommandResult
from app.schemas.vehicle_animation import (
    GetVehiclesAnimationRequest,
    GetVehiclesAnimationResponse,
    VehicleAnimationData,
    VehicleAnimationsEntity,
    VehicleAnimationSortCondition,
    VehicleAnimationSortDirection,
    VehicleAnimationSortField,
    ensure_route_ids,
)

router = APIRouter(tags=["Protocol: Transport portal"])
rest_router = APIRouter(tags=["REST API: Transport portal"])


@router.post(
    "/getVehiclesAnimation.php",
    response_model=GetVehiclesAnimationResponse,
    summary="Получить анимацию движения транспорта",
    description=(
        "Возвращает состояния и траектории транспортных средств для анимации. "
        "Фильтры: `curk` (`key > curk`), `rids` (список идентификаторов "
        "маршрутов через запятую), сортировка и постраничная выдача.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с результатом выполнения команды.",
)
async def get_vehicles_animation(
    request: GetVehiclesAnimationRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: VehicleAnimationServiceDep,
) -> GetVehiclesAnimationResponse:
    """Выполнить команду ``getVehiclesAnimation.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetVehiclesAnimationResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    animations = await service.load(request.data)
    return GetVehiclesAnimationResponse(r=CommandResult.OK, data=animations)


@rest_router.get(
    "/vehicles-animation",
    response_model=VehicleAnimationsEntity,
    summary="Получить анимацию движения транспорта (REST)",
    description=(
        "REST-вариант команды `getVehiclesAnimation.php`. Возвращает номер "
        "анимации `maxkey` (его клиент передаёт как `curk` в следующем запросе) "
        "и список `anims` с состояниями и траекториями транспортных средств. "
        "Фильтры — по `curk` и `rids`.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Номер анимации и список анимаций, по умолчанию по `key`.",
)
async def list_vehicles_animation(
    service: VehicleAnimationServiceDep,
    curk: Annotated[
        int | None,
        Query(description="Порог номера анимации: в выдачу попадают записи с `key > curk`."),
    ] = None,
    rids: Annotated[
        str | None,
        Query(description="Список идентификаторов маршрутов через запятую."),
        AfterValidator(ensure_route_ids),
    ] = None,
    sort: Annotated[
        VehicleAnimationSortField | None,
        Query(description="Поле сортировки."),
    ] = None,
    order: Annotated[
        VehicleAnimationSortDirection,
        Query(description="Направление сортировки: `asc` или `desc`."),
    ] = VehicleAnimationSortDirection.ASC,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=1000, description="Сколько записей вернуть (не более 1000)."),
    ] = None,
) -> VehicleAnimationsEntity:
    """Вернуть анимации транспорта без авторизации по протоколу."""

    sort_conditions: list[VehicleAnimationSortCondition] = []
    if sort is not None:
        sort_conditions.append(
            VehicleAnimationSortCondition.model_validate(
                {
                    "fieldName": sort,
                    "isDesc": order is VehicleAnimationSortDirection.DESC,
                }
            )
        )

    data = VehicleAnimationData.model_validate(
        {
            "curk": curk,
            "rids": rids,
            "sort": sort_conditions,
            "skip": skip,
            "take": take,
        }
    )
    return await service.load(data)
