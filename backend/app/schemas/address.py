"""Схемы команды ``getAddressByPosition``."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AddressByPositionData(BaseModel):
    """Параметры выполнения команды ``getAddressByPosition``."""

    model_config = ConfigDict(populate_by_name=True)

    lat: float = Field(
        ge=-90,
        le=90,
        description="Широта в градусах.",
        json_schema_extra={"example": 61.00417},
    )
    lng: float = Field(
        ge=-180,
        le=180,
        description="Долгота в градусах.",
        json_schema_extra={"example": 69.00194},
    )


class AddressByPositionRequest(BaseModel):
    """Тело запроса команды ``getAddressByPosition``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "getAddressByPosition",
                    "reg": 86002,
                    "data": {"lat": 61.00417, "lng": 69.00194},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getAddressByPosition"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: AddressByPositionData = Field(description="Координаты для определения адреса.")


class Address(BaseModel):
    """Компоненты адреса, определённые для пары координат.

    Все компоненты необязательны: пустой объект означает, что поблизости от
    запрошенной позиции адрес не найден.
    """

    model_config = ConfigDict(extra="forbid")

    # ``serialization_alias`` используется вместо ``alias``, чтобы статические
    # анализаторы (basedpyright) не требовали camelCase-имён при создании
    # объекта в коде, но при этом JSON-ответ оставался в формате протокола.
    house_number: str | None = Field(
        default=None,
        serialization_alias="houseNumber",
        description="Дом.",
    )
    road: str | None = Field(default=None, description="Улица.")
    city_district: str | None = Field(
        default=None,
        serialization_alias="cityDistrict",
        description="Район.",
    )
    city: str | None = Field(default=None, description="Город.")
    village: str | None = Field(default=None, description="Село.")
    state: str | None = Field(default=None, description="Область.")
    region: str | None = Field(default=None, description="Регион.")
    postcode: str | None = Field(default=None, description="Почтовый индекс.")
    country: str | None = Field(default=None, description="Страна.")
