"""Эндпоинты определения адреса по координатам.

Модуль содержит два варианта API:

* ``POST /getAddressByPosition`` — команда протокола ``Api10CommonController``
  с проверкой токена, номера контроллера и региона;
* ``GET /api/v1/addresses/nearest`` — REST-ресурс для доверенных клиентов,
  которому не нужно передавать учётные данные контроллера: они берутся из
  настроек сервера.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import AddressServiceDep, ControllerAuthorizerDep
from app.schemas.address import Address, AddressByPositionRequest
from app.schemas.common import CommandErrorResponse

router = APIRouter(tags=["Protocol: Address"])
rest_router = APIRouter(tags=["REST API: Address"])


@router.post(
    "/getAddressByPosition",
    response_model=Address | CommandErrorResponse,
    summary="Получить адрес по координатам",
    description=(
        "Определяет ближайший сохранённый адрес для переданных координат. "
        "Если в радиусе поиска адрес не найден, возвращается пустой объект.\n\n"
        "Успешный ответ содержит компоненты адреса без конверта. При ошибке "
        'авторизации возвращается конверт с `r = "no auth"` или '
        '`r = "denied"`.'
    ),
    responses={200: {"description": ("Компоненты адреса или конверт ошибки авторизации.")}},
)
async def get_address_by_position(
    request: AddressByPositionRequest,
    authorizer: ControllerAuthorizerDep,
    service: AddressServiceDep,
) -> Address | CommandErrorResponse:
    """Выполнить команду ``getAddressByPosition``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return CommandErrorResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    return await service.resolve(lat=request.data.lat, lng=request.data.lng)


@rest_router.get(
    "/addresses/nearest",
    response_model=Address,
    summary="Получить адрес по координатам (REST)",
    description=(
        "REST-вариант команды `getAddressByPosition`. Определяет ближайший "
        "сохранённый адрес для переданных координат.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера. Если в "
        "радиусе поиска адрес не найден, возвращается HTTP 404."
    ),
    response_description="Компоненты ближайшего адреса.",
    responses={404: {"description": "Адрес в радиусе поиска не найден."}},
)
async def get_nearest_address(
    service: AddressServiceDep,
    lat: Annotated[float, Query(ge=-90, le=90, description="Широта в градусах.")],
    lng: Annotated[float, Query(ge=-180, le=180, description="Долгота в градусах.")],
) -> Address:
    """Вернуть адрес по координатам без авторизации по протоколу команд."""

    address = await service.resolve(lat=lat, lng=lng)
    if not address.model_dump(exclude_none=True):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Адрес в радиусе поиска не найден.",
        )
    return address
