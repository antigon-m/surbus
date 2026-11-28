"""Схемы команд ``getRoutes.php`` и ``getRouteById.php``."""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class RouteSortField(StrEnum):
    """Поля маршрута, доступные для сортировки."""

    ID = "id"
    NAME = "name"
    NUMBER = "number"
    ROUTE_TYPE_ID = "routeTypeId"
    SHORT_NAME = "shortName"
    FROM_STATION = "fromStation"
    TO_STATION = "toStation"
    COMPANY_NAME = "companyName"
    PRICE = "price"


class RouteSortDirection(StrEnum):
    """Направление сортировки для REST-варианта."""

    ASC = "asc"
    DESC = "desc"


class RouteSortCondition(BaseModel):
    """Одно правило сортировки списка маршрутов."""

    model_config = ConfigDict(populate_by_name=True)

    field_name: RouteSortField = Field(
        alias="fieldName",
        description="Поле сортировки.",
    )
    is_desc: bool = Field(
        default=False,
        alias="isDesc",
        description="Сортировать по убыванию.",
    )


class RoutesData(BaseModel):
    """Параметры выполнения команды ``getRoutes.php``."""

    model_config = ConfigDict(populate_by_name=True)

    q: str | None = Field(
        default=None,
        description=(
            "Поисковая строка. Ищется по названию, короткому названию и "
            "начальной/конечной остановкам с условием `contains`."
        ),
    )
    sort: list[RouteSortCondition] = Field(
        default_factory=list,
        description="Правила сортировки. По умолчанию — по возрастанию `id`.",
    )
    skip: int = Field(default=0, ge=0, description="Сколько записей пропустить.")
    take: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Сколько записей вернуть (не более 1000). Без значения — все записи.",
    )


class RoutesRequest(BaseModel):
    """Тело запроса команды ``getRoutes.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getRoutes.php",
                    "reg": 86002,
                    "data": {
                        "q": "Центр",
                        "sort": [{"fieldName": "name", "isDesc": False}],
                        "skip": 0,
                        "take": 50,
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
    cd: Literal["getRoutes.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: RoutesData = Field(
        default_factory=RoutesData,
        description="Настройки для выполнения команды.",
    )


class RouteEntity(BaseModel):
    """Краткое описание маршрута."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    number: str = Field(description="Номер.")
    route_type_id: int = Field(
        serialization_alias="routeTypeId",
        description="Тип маршрута.",
    )
    short_name: str = Field(serialization_alias="shortName", description="Краткое название.")
    from_station: str = Field(
        serialization_alias="fromStation",
        description="Начальная остановка.",
    )
    to_station: str = Field(
        serialization_alias="toStation",
        description="Конечная остановка.",
    )
    tags: dict[str, Any] = Field(
        default_factory=dict,
        description="Список тэгов.",
    )
    company_name: str = Field(
        serialization_alias="companyName",
        description="Перевозчик.",
    )
    price: float = Field(description="Стоимость проезда.")


class RoutesResponse(CommandResponse[list[RouteEntity]]):
    """Ответ команды ``getRoutes.php``."""


class RouteByIdData(BaseModel):
    """Параметры выполнения команды ``getRouteById.php``."""

    model_config = ConfigDict(populate_by_name=True)

    id: str | None = Field(
        default=None,
        description="Идентификатор маршрута. Без значения — все маршруты.",
    )


class RouteByIdRequest(BaseModel):
    """Тело запроса команды ``getRouteById.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getRouteById.php",
                    "reg": 86002,
                    "data": {"id": "1"},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getRouteById.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: RouteByIdData = Field(
        default_factory=RouteByIdData,
        description="Настройки для выполнения команды.",
    )


class RoutePointEntity(BaseModel):
    """Точка подмаршрута."""

    model_config = ConfigDict(from_attributes=True)

    lat: float = Field(description="Широта.")
    lng: float = Field(description="Долгота.")


class RouteStationEntity(BaseModel):
    """Остановка подмаршрута."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор остановки.")
    station_id: int = Field(serialization_alias="stationId", description="Идентификатор остановки.")
    name: str = Field(description="Название.")
    position_latitude: float = Field(
        serialization_alias="positionLatitude",
        description="Широта.",
    )
    position_longitude: float = Field(
        serialization_alias="positionLongitude",
        description="Долгота.",
    )
    direction_to: str | None = Field(
        serialization_alias="directionTo",
        default=None,
        description="Направление остановки.",
    )
    direction: int = Field(description="Азимут.")


class RouteSubrouteEntity(BaseModel):
    """Подмаршрут с точками и остановками."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор подмаршрута.")
    name: str = Field(description="Название.")
    points: list[RoutePointEntity] = Field(
        default_factory=list,
        description="Точки подмаршрута.",
    )
    stations: list[RouteStationEntity] = Field(
        default_factory=list,
        description="Остановки подмаршрута.",
    )


class RouteByIdEntity(BaseModel):
    """Подробное описание маршрута."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    short_name: str = Field(serialization_alias="shortName", description="Краткое название.")
    number: str = Field(description="Номер маршрута.")
    from_station: str = Field(
        serialization_alias="fromStation",
        description="Начальная остановка.",
    )
    to_station: str = Field(
        serialization_alias="toStation",
        description="Конечная остановка.",
    )
    type: str = Field(description="Тип маршрута.")
    subroutes: list[RouteSubrouteEntity] = Field(
        default_factory=list,
        description="Подмаршруты.",
    )
    company_name: str = Field(
        serialization_alias="companyName",
        description="Перевозчик.",
    )
    price: float = Field(description="Стоимость проезда.")


class RouteByIdResponse(CommandResponse[list[RouteByIdEntity]]):
    """Ответ команды ``getRouteById.php``."""
