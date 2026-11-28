"""Схемы команды ``getStations.php``."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse
from app.schemas.tag import TagEntity


class StationsData(BaseModel):
    """Параметры выполнения команды ``getStations.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    q: str | None = Field(
        default=None,
        description="Поисковая строка по названию, описанию и адресу остановки.",
    )
    skip: int = Field(default=0, ge=0, description="Сколько записей пропустить.")
    take: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Сколько записей вернуть (не более 1000). Без значения — все записи.",
    )


class GetStationsRequest(BaseModel):
    """Тело запроса команды ``getStations.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getStations.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "q": "Вокзал", "skip": 0, "take": 50},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getStations.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: StationsData = Field(
        default_factory=StationsData,
        description="Настройки для выполнения команды.",
    )


class StationEntity(BaseModel):
    """Остановка общественного транспорта."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    description: str | None = Field(default=None, description="Описание.")
    address: str | None = Field(
        default=None,
        serialization_alias="adress",
        description="Адрес (в ответе портала поле называется `adress`).",
    )
    direction: int | None = Field(default=None, description="Направление (азимут).")
    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")
    short_name: str | None = Field(
        default=None,
        serialization_alias="shortname",
        description="Короткое название (в ответе портала поле называется `shortname`).",
    )
    tags: list[TagEntity] = Field(default_factory=list, description="Тэги остановки.")


class StationsResponse(CommandResponse[list[StationEntity]]):
    """Ответ команды ``getStations.php``."""
