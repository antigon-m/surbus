"""Схемы команды ``getStationRoutes.php``."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class StationRoutesData(BaseModel):
    """Параметры выполнения команды ``getStationRoutes.php``."""

    model_config = ConfigDict(populate_by_name=True)

    sid: int = Field(description="Идентификатор остановки.")


class StationRoutesRequest(BaseModel):
    """Тело запроса команды ``getStationRoutes.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getStationRoutes.php",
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
    cd: Literal["getStationRoutes.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: StationRoutesData = Field(description="Настройки для выполнения команды.")


class StationRouteEntity(BaseModel):
    """Маршрут, проходящий через остановку."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Идентификатор.")
    name: str = Field(description="Название.")
    short_name: str = Field(serialization_alias="shortName", description="Короткое название.")
    number: str = Field(description="Номер маршрута.")
    route_type_id: int = Field(
        serialization_alias="routeTypeId",
        description="Тип маршрута.",
    )
    route_regular_type_id: int = Field(
        serialization_alias="routeRegularTypeId",
        description="Тип сообщения маршрута.",
    )
    is_active: int = Field(serialization_alias="isActive", description="Активен.")
    length: float = Field(description="Протяжённость.")
    duration: float = Field(description="Длительность.")
    note: str | None = Field(default=None, description="Заметки.")


class StationRoutesResponse(CommandResponse[list[StationRouteEntity]]):
    """Ответ команды ``getStationRoutes.php``."""
