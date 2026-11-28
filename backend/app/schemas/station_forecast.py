"""Схемы команды ``getStationForecasts.php``."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class StationForecastsData(BaseModel):
    """Параметры выполнения команды ``getStationForecasts.php``."""

    model_config = ConfigDict(populate_by_name=True)

    sid: int | None = Field(
        default=None,
        description="Идентификатор остановки. Без значения — все остановки.",
    )


class StationForecastsRequest(BaseModel):
    """Тело запроса команды ``getStationForecasts.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getStationForecasts.php",
                    "reg": 86002,
                    "data": {"sid": 10},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getStationForecasts.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: StationForecastsData = Field(
        default_factory=StationForecastsData,
        description="Настройки для выполнения команды.",
    )


class StationForecastEntity(BaseModel):
    """Прогноз прибытия транспортных средств к остановке."""

    model_config = ConfigDict(from_attributes=True)

    station_id: int = Field(
        serialization_alias="stationId",
        description="Идентификатор остановки.",
    )
    device_code: str = Field(
        serialization_alias="deviceCode",
        description="Код навигационного устройства.",
    )
    route_id: int = Field(serialization_alias="routeId", description="Идентификатор маршрута.")
    route_short_name: str = Field(
        serialization_alias="routeShortName",
        description="Короткое название маршрута.",
    )
    route_name: str = Field(serialization_alias="routeName", description="Название маршрута.")
    route_number: str = Field(
        serialization_alias="routeNumber",
        description="Номер маршрута.",
    )
    route_type_id: int = Field(
        serialization_alias="routeTypeId",
        description="Тип маршрута.",
    )
    subroute_id: int = Field(serialization_alias="subrouteId", description="Подмаршрут.")
    last_station: str = Field(
        serialization_alias="lastStation",
        description="Последняя пройденная остановка.",
    )
    where_go: str = Field(
        serialization_alias="whereGo",
        description="Направление движения.",
    )
    arrival_time_in_sec: int = Field(
        serialization_alias="arrivalTimeInSec",
        description="Прогноз прибытия в секундах.",
    )
    type_id: int = Field(
        serialization_alias="typeId",
        description=("Тип прогноза: 1 — ТС едет в рейсе, 2 — ТС стоит на конечной остановке."),
    )
    vehicle_tag_ids: list[int] = Field(
        default_factory=list,
        serialization_alias="vehicleTagIds",
        description="Идентификаторы меток транспортных средств.",
    )


class StationForecastsResponse(CommandResponse[list[StationForecastEntity]]):
    """Ответ команды ``getStationForecasts.php``."""
