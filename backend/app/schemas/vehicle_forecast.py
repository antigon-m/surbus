"""Схемы команды ``getVehicleForecasts.php``."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class VehicleForecastsData(BaseModel):
    """Параметры выполнения команды ``getVehicleForecasts.php``."""

    model_config = ConfigDict(populate_by_name=True)

    device_code: str | None = Field(
        default=None,
        alias="deviceCode",
        description="Код навигационного устройства. Без значения — все устройства.",
    )


class VehicleForecastsRequest(BaseModel):
    """Тело запроса команды ``getVehicleForecasts.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getVehicleForecasts.php",
                    "reg": 86002,
                    "data": {"deviceCode": "A1"},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getVehicleForecasts.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: VehicleForecastsData = Field(
        default_factory=VehicleForecastsData,
        description="Настройки для выполнения команды.",
    )


class VehicleForecastEntity(BaseModel):
    """Прогноз прибытия транспортного средства к остановке."""

    model_config = ConfigDict(from_attributes=True)

    arrt: int = Field(description="Время прибытия в секундах.")
    stid: str = Field(description="Идентификатор остановки.")
    # В спецификации тип указан как integer, но поле содержит название
    # остановки, поэтому используется строка.
    stname: str = Field(description="Название остановки.")
    stdescr: str | None = Field(default=None, description="Описание остановки.")
    lat: str = Field(description="Широта.")
    lng: str = Field(description="Долгота.")
    dir: int = Field(description="Направление.")


class VehicleForecastsResponse(CommandResponse[list[VehicleForecastEntity]]):
    """Ответ команды ``getVehicleForecasts.php``."""
