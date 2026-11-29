"""REST-эндпоинт истории GPS-наблюдений транспорта.

Ресурс публикуется только под версионированным префиксом и не требует учётных
данных контроллера: данные собирает фоновый коллектор сервиса.
"""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import VehiclePositionServiceDep
from app.schemas.vehicle_position import (
    VehiclePositionEntity,
    VehiclePositionOrder,
    VehiclePositionsData,
)

rest_router = APIRouter(tags=["REST API: Transport portal"])


@rest_router.get(
    "/vehicles-positions",
    response_model=list[VehiclePositionEntity],
    summary="Получить историю GPS-наблюдений транспорта (REST)",
    description=(
        "Возвращает временной ряд GPS-меток транспорта, собранных фоновым "
        "коллектором: координаты, скорость, курс, маршрут и статус. "
        "Фильтры — по устройству, маршруту, номеру маршрута и периоду.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: это собственный ресурс сервиса, а не команда протокола "
        "портала."
    ),
    response_description="Список GPS-наблюдений (по умолчанию — от новых к старым).",
)
async def list_vehicle_positions(
    service: VehiclePositionServiceDep,
    device_code: Annotated[
        str | None,
        Query(alias="deviceCode", description="Код навигационного устройства."),
    ] = None,
    rid: Annotated[
        int | None,
        Query(description="Идентификатор маршрута."),
    ] = None,
    rnum: Annotated[
        str | None,
        Query(description="Номер маршрута."),
    ] = None,
    since: Annotated[
        dt.datetime | None,
        Query(description="Начало периода (UTC, ISO 8601)."),
    ] = None,
    until: Annotated[
        dt.datetime | None,
        Query(description="Конец периода (UTC, ISO 8601)."),
    ] = None,
    order: Annotated[
        VehiclePositionOrder,
        Query(description="Порядок по времени наблюдения: `asc` или `desc`."),
    ] = VehiclePositionOrder.DESC,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить.")] = 0,
    take: Annotated[
        int | None,
        Query(ge=0, le=10_000, description="Сколько записей вернуть (не более 10 000)."),
    ] = None,
) -> list[VehiclePositionEntity]:
    """Вернуть историю GPS-наблюдений транспорта."""

    data = VehiclePositionsData.model_validate(
        {
            "deviceCode": device_code,
            "rid": rid,
            "rnum": rnum,
            "since": since,
            "until": until,
            "order": order,
            "skip": skip,
            "take": take,
        }
    )
    return await service.load(data)
