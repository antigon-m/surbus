"""Схемы команды ``getRegions.php``."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class RegionsData(BaseModel):
    """Параметры выполнения команды ``getRegions.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )


class GetRegionsRequest(BaseModel):
    """Тело запроса команды ``getRegions.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getRegions.php",
                    "reg": 86002,
                    "data": {"wuid": 1},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getRegions.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: RegionsData = Field(
        default_factory=RegionsData,
        description="Настройки для выполнения команды.",
    )


class RegionEntity(BaseModel):
    """Регион, обслуживаемый транспортным порталом."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    lat: float | None = Field(default=None, description="Широта центра региона.")
    lng: float | None = Field(default=None, description="Долгота центра региона.")
    zoom: int | None = Field(default=None, description="Масштаб карты по умолчанию.")


class RegionsResponse(CommandResponse[list[RegionEntity]]):
    """Ответ команды ``getRegions.php``."""
