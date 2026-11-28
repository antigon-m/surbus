"""Схемы команд дорожных событий."""

import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class RoadEventData(BaseModel):
    """Параметры выполнения команды ``addRoadEvent.php``."""

    model_config = ConfigDict(populate_by_name=True)

    title: str = Field(min_length=1, description="Заголовок.")
    type_id: int = Field(alias="typeId", description="Тип дорожного события.")
    lat: float = Field(ge=-90, le=90, description="Широта.")
    lng: float = Field(ge=-180, le=180, description="Долгота.")
    web_user_id: int = Field(
        alias="webUserId",
        description="Идентификатор пользователя.",
    )


class AddRoadEventRequest(BaseModel):
    """Тело запроса команды ``addRoadEvent.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "addRoadEvent.php",
                    "reg": 86002,
                    "data": {
                        "title": "Дорожные работы",
                        "typeId": 1,
                        "lat": 61.00417,
                        "lng": 69.00194,
                        "webUserId": 1,
                    },
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["addRoadEvent.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: RoadEventData = Field(description="Настройки для выполнения команды.")


class AddRoadEventResponse(CommandResponse[int]):
    """Ответ команды ``addRoadEvent.php``: ``data`` — идентификатор события."""


class RestRoadEventRequest(RoadEventData):
    """Тело REST-запроса добавления дорожного события.

    Учётные данные контроллера не передаются: REST-эндпоинт использует
    конфигурацию сервера. Имена `typeId`/`webUserId` сохраняются для
    совместимости с протоколом.
    """


class RoadEventsData(BaseModel):
    """Параметры выполнения команды ``getRoadEvents.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )


class GetRoadEventsRequest(BaseModel):
    """Тело запроса команды ``getRoadEvents.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "getRoadEvents.php",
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
    cd: Literal["getRoadEvents.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: RoadEventsData = Field(
        default_factory=RoadEventsData,
        description="Настройки для выполнения команды.",
    )


class RoadEventTypeEntity(BaseModel):
    """Тип дорожного события."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    icon_name: str | None = Field(
        default=None,
        serialization_alias="iconName",
        description="Имя иконки.",
    )


class RoadEventStatusEntity(BaseModel):
    """Статус дорожного события."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    is_default: bool = Field(
        serialization_alias="isDefault",
        description="Статус по умолчанию.",
    )
    is_hidden: bool = Field(
        serialization_alias="isHidden",
        description="Признак скрытого статуса.",
    )


class RoadEventEntity(BaseModel):
    """Дорожное событие."""

    id: int = Field(description="Идентификатор.")
    title: str = Field(description="Заголовок.")
    creation_time_utc: datetime.datetime = Field(
        serialization_alias="creationTimeUtc",
        description="Дата создания, UTC.",
    )
    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")
    type: RoadEventTypeEntity | None = Field(default=None, description="Тип события.")
    status: RoadEventStatusEntity | None = Field(default=None, description="Статус события.")


class RoadEventsResponse(CommandResponse[list[RoadEventEntity]]):
    """Ответ команды ``getRoadEvents.php``."""


class RoadEventTypesData(BaseModel):
    """Параметры выполнения команды ``getRoadEventTypes.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )


class GetRoadEventTypesRequest(BaseModel):
    """Тело запроса команды ``getRoadEventTypes.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 23,
                    "cd": "getRoadEventTypes.php",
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
    cd: Literal["getRoadEventTypes.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: RoadEventTypesData = Field(
        default_factory=RoadEventTypesData,
        description="Настройки для выполнения команды.",
    )


class RoadEventTypesResponse(CommandResponse[list[RoadEventTypeEntity]]):
    """Ответ команды ``getRoadEventTypes.php``."""
