"""Эндпоинт сведений о транспортном средстве.

``POST /getVehicleInfo.php`` — команда протокола
``Api10TransportPortalController`` (`ct = 26`). Команда не описана в
документации, но используется клиентом портала для карточки ТС; её контракт
восстановлен по клиентскому приложению.

REST-аналог ``GET /api/v1/vehicles/{device_code}`` опубликован только под
версионированным префиксом и не требует передачи учётных данных контроллера.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from app.api.deps import TransportPortalAuthorizerDep, VehicleInfoServiceDep
from app.core.enums import CommandResult
from app.schemas.vehicle_info import (
    GetVehicleInfoRequest,
    GetVehicleInfoResponse,
    VehicleInfoData,
    VehicleInfoEntity,
)

router = APIRouter(tags=["Protocol: Transport portal"])
rest_router = APIRouter(tags=["REST API: Transport portal"])

_NOT_FOUND_DETAIL = "Транспортное средство не найдено."


@router.post(
    "/getVehicleInfo.php",
    response_model=GetVehicleInfoResponse,
    summary="Получить сведения о транспортном средстве",
    description=(
        "Возвращает снимок состояния транспортного средства по коду "
        "навигационного устройства `deviceCode` и сведения о его маршруте. "
        'Если ТС не найдено, возвращается `r = "ok"` без данных.\n\n'
        "Перед выполнением команды проверяются учётные данные контроллера "
        "транспортного портала: `t`, `ct` и `reg`. При ошибке авторизации "
        'возвращается HTTP 200 с `r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со сведениями о ТС.",
)
async def get_vehicle_info(
    request: GetVehicleInfoRequest,
    authorizer: TransportPortalAuthorizerDep,
    service: VehicleInfoServiceDep,
) -> GetVehicleInfoResponse:
    """Выполнить команду ``getVehicleInfo.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetVehicleInfoResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    vehicle = await service.get(request.data)
    return GetVehicleInfoResponse(r=CommandResult.OK, data=vehicle)


@rest_router.get(
    "/vehicles/{device_code}",
    response_model=VehicleInfoEntity,
    summary="Получить сведения о транспортном средстве (REST)",
    description=(
        "REST-вариант команды `getVehicleInfo.php`. Возвращает снимок "
        "состояния ТС и сведения о его маршруте.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Сведения о транспортном средстве.",
    responses={404: {"description": "Транспортное средство не найдено."}},
)
async def get_vehicle(
    service: VehicleInfoServiceDep,
    device_code: Annotated[str, Path(description="Код навигационного устройства.")],
) -> VehicleInfoEntity:
    """Вернуть сведения о ТС без авторизации по протоколу."""

    vehicle = await service.get(VehicleInfoData.model_validate({"deviceCode": device_code}))
    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=_NOT_FOUND_DETAIL,
        )
    return vehicle
